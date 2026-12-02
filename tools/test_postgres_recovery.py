"""Run recovery tests against an isolated temporary PostgreSQL Docker container."""
import os
from pathlib import Path
import secrets
import subprocess
import sys
import time
import uuid

ROOT=Path(__file__).resolve().parents[1]


def main():
    password=secrets.token_urlsafe(32)
    env={**os.environ,"POSTGRES_PASSWORD":password}
    identifier=None
    try:
        identifier=subprocess.check_output(["docker","run","--rm","-d","--name","portfolio-recovery-"+uuid.uuid4().hex[:8],
            "-e","POSTGRES_PASSWORD","-e","POSTGRES_DB=portfolio_test","-p","127.0.0.1::5432","postgres:17-alpine"],env=env,text=True).strip()
        print("Started isolated PostgreSQL test container; credentials withheld.",flush=True)
        deadline=time.monotonic()+90
        while subprocess.run(["docker","exec",identifier,"pg_isready","-U","postgres","-d","portfolio_test"],capture_output=True).returncode:
            if time.monotonic()>=deadline:raise RuntimeError("PostgreSQL did not become ready.")
            time.sleep(.5)
        address=subprocess.check_output(["docker","port",identifier,"5432/tcp"],text=True).strip()
        port=address.rsplit(":",1)[1]
        env["TEST_POSTGRES_URL"]=f"postgresql+psycopg://postgres:{password}@127.0.0.1:{port}/portfolio_test"
        result=subprocess.run([sys.executable,"-m","pytest","-q","--tb=short"],cwd=ROOT,env=env)
        return result.returncode
    finally:
        if identifier:
            subprocess.run(["docker","rm","-f",identifier],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
            print("Removed isolated PostgreSQL test container.",flush=True)


if __name__=="__main__":raise SystemExit(main())
