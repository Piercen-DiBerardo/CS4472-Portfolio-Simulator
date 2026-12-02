"""Measure the workbook workloads against a running deployment, without admin actions.

Uses only prices already served by the specified application. No fixture fallback.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime,timezone
import json
import math
from pathlib import Path
import time
from urllib.request import Request,urlopen


def request(url,body=None):
    req=Request(url,data=None if body is None else json.dumps(body).encode(),headers={"Content-Type":"application/json"})
    with urlopen(req,timeout=20) as response:return json.load(response)


def measure(url,body,concurrency,limit):
    def send(_):
        start=time.perf_counter()
        try:
            result=request(url,body)
            return time.perf_counter()-start,"result" in result,None
        except Exception as error:return time.perf_counter()-start,False,type(error).__name__
    with ThreadPoolExecutor(max_workers=concurrency) as pool:results=list(pool.map(send,range(100)))
    successful=[duration for duration,ok,_ in results if ok]
    within=sum(ok and duration<=limit for duration,ok,_ in results)
    return {"requests":100,"concurrency":concurrency,"threshold_seconds":limit,"success_count":len(successful),
            "within_threshold_count":within,"passed":within>=95,
            "p95_seconds":sorted(successful)[math.ceil(.95*len(successful))-1] if successful else None,
            "errors":[error for _,ok,error in results if not ok]}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--consumer",default="http://localhost:3000")
    parser.add_argument("--output",default="test-results/deployment-load.json")
    parser.add_argument("--label",required=True,help="Describe environment and instance sizing; state one- or two-instance S3.")
    args=parser.parse_args()
    services=request(args.consumer.rstrip("/")+"/api/discovery")["services"]
    results=[]
    hashes=set()
    for service in services:
        url=service["url"].rstrip("/")
        catalog=request(url+"/api/stocks")
        if catalog["dataset"].get("synthetic"):
            raise SystemExit("Deployment verification requires real imported prices.")
        stocks=catalog["stocks"][:10]
        if len(stocks)<10:raise SystemExit("At least ten dataset stocks are needed for the stated QR workloads.")
        hashes.add(catalog["dataset"]["sha256"])
        start=max(s["first_date"] for s in stocks);end=min(s["last_date"] for s in stocks)
        portfolio={"weight_unit":"percent","currency":catalog["dataset"]["currency"],"capital":10000,
                   "holdings":[{"symbol":s["symbol"],"weight":10} for s in stocks]}
        sid=service["service_id"]
        body={"symbols":[s["symbol"] for s in stocks],"start":start,"end":end} if sid=="s4" else {"portfolio":portfolio,"start":start,"end":end}
        workload=(20,.3) if sid=="s1" else (10,1) if sid=="s5" else (10,3)
        results.append({"service":sid,**measure(url+"/api/analyze",body,*workload)})
        if sid=="s3":results.append({"service":sid,"requirement":"S3-QR3",**measure(url+"/api/analyze",body,25,6)})
    passed={s["service_id"] for s in services}=={"s1","s2","s3","s4","s5"} and len(hashes)==1 and all(r["passed"] for r in results)
    report={"environment":args.label,"timestamp":datetime.now(timezone.utc).isoformat(),"dataset_hashes":sorted(hashes),
            "measurement":"HTTP end-to-end from this machine; valid requests; no warmup exclusion", "passed":passed,"results":results}
    path=Path(args.output);path.parent.mkdir(parents=True,exist_ok=True);path.write_text(json.dumps(report,indent=2)+"\n")
    print(json.dumps(report,indent=2))
    raise SystemExit(0 if passed else 1)


if __name__=="__main__":main()
