"""Start both registries and five services with Gunicorn; optionally start Next.js.

Ctrl-C gracefully deregisters services and terminates all child processes.
"""
import argparse
from contextlib import closing
import os
from pathlib import Path
import secrets
import signal
import socket
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools.settings import read_settings


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--with-frontend", action="store_true")
    parser.add_argument("--production", action="store_true", help="Run an already-built Next.js frontend.")
    parser.add_argument("--data", default=str(ROOT / "data/private/prices.csv"))
    parser.add_argument("--port-offset",type=int,default=0,help="Run an isolated verification stack without stopping an existing local stack.")
    args = parser.parse_args()
    processes = []
    if not Path(args.data).exists():
        parser.exit(1, "Real price data is missing. Follow README.md to configure your Alpha Vantage key and import the 2025 snapshot first.\n")
    offset=args.port_offset
    if not 0<=offset<=50000:parser.error("Port offset must be between 0 and 50000.")
    frontend_port=3000+offset
    ports = [p+offset for p in [8100, 8101, 8201, 8202, 8203, 8204, 8205]] + ([frontend_port] if args.with_frontend else [])
    for port in ports:
        with closing(socket.socket()) as sock:
            try: sock.bind(("127.0.0.1", port))
            except PermissionError: parser.exit(1, "Local network binding is not permitted in this execution environment.\n")
            except OSError: parser.exit(1, f"Port {port} is already in use. Stop the previous process first.\n")
    token = os.environ.get("REGISTRY_TOKEN") or read_settings().get("REGISTRY_TOKEN") or secrets.token_urlsafe(32)
    database_settings = {**read_settings(ROOT/".env.databases"), **os.environ}
    inherited = {key:value for key,value in os.environ.items() if key != "ALPHA_VANTAGE_API_KEY"}
    env = {**inherited, "REGISTRY_TOKEN": token, "DATA_PATH": str(Path(args.data).resolve()),
           "REGISTRY_URLS": f"http://127.0.0.1:{8100+offset},http://127.0.0.1:{8101+offset}",
           "CORS_ORIGINS": f"http://localhost:{frontend_port},http://127.0.0.1:{frontend_port}", "PYTHONUNBUFFERED": "1",
           "PORT":str(frontend_port)}
    logdir = ROOT / "test-results" / (f"local-logs-{offset}" if offset else "local-logs")
    logdir.mkdir(parents=True, exist_ok=True)
    handles = []
    stopping = False

    def cleanup(*_):
        nonlocal stopping
        if stopping: return
        stopping = True
        # Analytical services exit before registries so deregistration can succeed.
        for process in reversed(processes):
            if process.poll() is None:
                os.killpg(process.pid, signal.SIGTERM)
                try: process.wait(timeout=12)
                except subprocess.TimeoutExpired: os.killpg(process.pid, signal.SIGKILL); process.wait()
        for handle in handles: handle.close()

    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))
    try:
        for component, base_port in [("registry",8100),("registry",8101), *[(f"s{i}",8200+i) for i in range(1,6)]]:
            port=base_port+offset
            log = (logdir / f"{component}-{port}.log").open("w")
            handles.append(log)
            child_env = {**env, "COMPONENT":component,"PORT":str(port),"PUBLIC_URL":f"http://127.0.0.1:{port}"}
            database_key = ("REGISTRY_PRIMARY_DATABASE_URL" if base_port==8100 else "REGISTRY_BACKUP_DATABASE_URL") if component=="registry" else component.upper()+"_DATABASE_URL"
            database_url = database_settings.get(database_key) or (database_settings.get("ANALYSIS_DATABASE_URL") if component!="registry" else None)
            if database_url:child_env["DATABASE_URL"]=database_url
            if component=="registry":child_env["REGISTRY_NAMESPACE"]=f"registry-{port}"
            child = subprocess.Popen([sys.executable,"-m","gunicorn","--config","gunicorn.conf.py","simulator.app:create_app()"],
                                     cwd=ROOT/"backend",env=child_env,stdout=log,stderr=log,start_new_session=True)
            processes.append(child)
        if args.with_frontend:
            log = (logdir / "frontend.log").open("w"); handles.append(log)
            frontend_env = {key:value for key,value in env.items() if key != "REGISTRY_TOKEN" and not key.endswith("DATABASE_URL") and key != "TEST_POSTGRES_URL"}
            processes.append(subprocess.Popen(["npm","run","start" if args.production else "dev"],cwd=ROOT/"frontend",env=frontend_env,
                                              stdout=log,stderr=log,start_new_session=True))
        print(f"Portfolio Lab is starting. Open http://localhost:{frontend_port} (when frontend is enabled).", flush=True)
        print(f"Process logs: {logdir}\nPress Ctrl-C to stop all components.", flush=True)
        while True:
            failed = [p for p in processes if p.poll() is not None]
            if failed:
                raise RuntimeError(f"A component exited unexpectedly. Inspect {logdir}")
            time.sleep(.5)
    except KeyboardInterrupt:
        pass
    finally:
        cleanup()


if __name__ == "__main__":
    main()
