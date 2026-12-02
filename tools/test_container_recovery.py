"""Verify registry and queued-analysis recovery across disposable container replacement."""
import argparse
import json
import subprocess
import uuid


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--image",default="portfolio-lab-backend-recovery")
    args=parser.parse_args()
    volume="portfolio-recovery-test-"+uuid.uuid4().hex[:12]
    subprocess.run(["docker","volume","create",volume],check=True,stdout=subprocess.DEVNULL)
    def run(component,script,*values):
        return subprocess.check_output(["docker","run","--rm","--network","none","-v",volume+":/app/state",
            "-e","COMPONENT="+component,args.image,"python","-c",script,*values],text=True).strip()
    try:
        run("registry","""
from simulator.app import create_app
app=create_app({'REGISTRY_TOKEN':'isolated-test-token-123456789','LEASE_TTL':60})
app.extensions['registry'].register({'instance_id':'test-instance','service_id':'s1','name':'Builder','description':'Container recovery test','url':'http://localhost:8201'})
""")
        run("registry","""
from simulator.app import create_app
app=create_app({'REGISTRY_TOKEN':'isolated-test-token-123456789','LEASE_TTL':60})
assert app.extensions['registry'].search()[0]['service_id']=='s1'
app.extensions['registry'].remove('test-instance')
""")
        run("registry","""
from simulator.app import create_app
app=create_app({'REGISTRY_TOKEN':'isolated-test-token-123456789','LEASE_TTL':60})
assert app.extensions['registry'].search()==[]
""")
        job_id=run("s2","""
from simulator.app import create_app
app=create_app({'START_WORKER':False,'START_PUBLISHER':False})
data=app.extensions['dataset'];stocks=data.catalog[:2]
body={'portfolio':{'weight_unit':'percent','currency':data.currency,'capital':10000,'holdings':[{'symbol':s['symbol'],'weight':w} for s,w in zip(stocks,[60,40])]},'start':stocks[0]['first_date'],'end':stocks[0]['last_date']}
print(app.extensions['jobs'].submit(body,'container-recovery','a'*64))
""")
        run("s2","""
import sys
from simulator.app import create_app
app=create_app({'START_WORKER':False,'START_PUBLISHER':False})
assert app.extensions['jobs'].get(sys.argv[1],'a'*64)['status']=='queued'
assert app.extensions['job_worker'].run_one()
assert app.extensions['jobs'].get(sys.argv[1],'a'*64)['status']=='completed'
""",job_id)
        run("s2","""
import sys
from simulator.app import create_app
app=create_app({'START_WORKER':False,'START_PUBLISHER':False})
assert app.extensions['jobs'].get(sys.argv[1],'a'*64)['status']=='completed'
""",job_id)
        print("Registry renewals/deletions, queued work, and completed results survived container replacement.")
    finally:
        subprocess.run(["docker","volume","rm",volume],check=True,stdout=subprocess.DEVNULL)
        print("Removed disposable recovery-test volume.")


if __name__=="__main__":main()
