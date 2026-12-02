"""Deploy prebuilt images to an already selected IBM Code Engine project.

Default is a dry run. Requires IBM CLI login/project selection and --apply to mutate cloud resources.
No credentials appear in generated command arguments or normal output.
"""
import argparse
import json
import os
from pathlib import Path
import shlex
import subprocess
import sys
import tempfile

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from tools.settings import read_settings


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--backend-image",required=True)
    parser.add_argument("--frontend-image",required=True)
    parser.add_argument("--registry-secret", help="Name of the Code Engine registry secret for pulling private images.")
    parser.add_argument("--prefix",default="portfolio")
    parser.add_argument("--database-config",default=str(ROOT/".env.databases"),help="Ignored local file containing cloud PostgreSQL URLs.")
    parser.add_argument("--apply",action="store_true")
    args=parser.parse_args()
    if not args.prefix.replace("-", "").isalnum() or len(args.prefix)>30:
        parser.error("Use a short alphanumeric/hyphen prefix.")
    token=os.environ.get("REGISTRY_TOKEN") or read_settings().get("REGISTRY_TOKEN","")
    if args.apply and len(token)<24:parser.error("Set a random REGISTRY_TOKEN in local .env first.")

    def command(*parts,capture=False):
        cmd=["ibmcloud","ce",*parts]
        if not args.apply:
            print(shlex.join(cmd));return "https://"+str(parts[3])+".example" if capture else None
        return subprocess.check_output(cmd,text=True).strip() if capture else subprocess.run(cmd,check=True)

    databases=read_settings(args.database_config)
    component_urls={
        "registry-primary":databases.get("REGISTRY_PRIMARY_DATABASE_URL",""),
        "registry-backup":databases.get("REGISTRY_BACKUP_DATABASE_URL",""),
        **{f"s{i}":databases.get(f"S{i}_DATABASE_URL") or databases.get("ANALYSIS_DATABASE_URL","") for i in range(1,6)},
    }
    if args.apply and any(not url.startswith(("postgresql://","postgres://","postgresql+psycopg://")) for url in component_urls.values()):
        parser.error("Configure PostgreSQL URLs for both registries and all analytical services in --database-config. Ephemeral cloud files are not durable recovery storage.")

    def state_secret(component):
        secret=args.prefix+"-"+component+"-state"
        if args.apply:
            with tempfile.NamedTemporaryFile(mode="w",prefix="portfolio-secret-",delete=False) as f:
                path=Path(f.name)
                f.write("REGISTRY_TOKEN="+token+"\nDATABASE_URL="+component_urls[component]+"\n")
            try:command("secret","create","--name",secret,"--from-env-file",str(path))
            finally:path.unlink(missing_ok=True)
        else:print(f"# Create {secret} from a private temporary file containing REGISTRY_TOKEN and DATABASE_URL; values withheld.")
        return secret

    def create(name,image,port,component=None,instances=1):
        parts=["application","create","--name",name,"--image",image,"--port",str(port),
               "--min-scale",str(instances),"--max-scale",str(instances),"--cpu","0.5","--memory","1G"]
        if args.registry_secret:
            parts.extend(["--registry-secret", args.registry_secret])
        if component:
            identity=name[len(args.prefix)+1:]
            parts.extend(["--env","COMPONENT="+component,"--env-from-secret",state_secret(identity)])
            if component=="registry":parts.extend(["--env","REGISTRY_NAMESPACE="+name])
        command(*parts)
        return command("application","get","--name",name,"--output","url","--quiet",capture=True)

    primary=create(args.prefix+"-registry-primary",args.backend_image,8000,"registry")
    backup=create(args.prefix+"-registry-backup",args.backend_image,8000,"registry")
    urls={sid:create(args.prefix+"-"+sid,args.backend_image,8000,sid,2 if sid=="s3" else 1) for sid in ["s1","s2","s3","s4","s5"]}
    consumer=create(args.prefix+"-consumer",args.frontend_image,3000)
    registries=primary+","+backup
    command("application","update","--name",args.prefix+"-consumer","--env","REGISTRY_URLS="+registries)
    for sid,url in urls.items():
        command("application","update","--name",args.prefix+"-"+sid,
                "--env","REGISTRY_URLS="+registries,"--env","PUBLIC_URL="+url,
                "--env","CORS_ORIGINS="+consumer)
    print("Consumer URL:",consumer)
    if args.apply:
        target=ROOT/"test-results/cloud-endpoints.json";target.parent.mkdir(parents=True,exist_ok=True)
        target.write_text(json.dumps({"consumer":consumer,"primary":primary,"backup":backup,"services":urls},indent=2)+"\n")


if __name__=="__main__":main()
