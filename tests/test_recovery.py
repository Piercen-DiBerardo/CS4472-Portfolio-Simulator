"""Durable restart, worker-crash, authorization, fencing and backup tests."""
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import uuid
import pytest
from sqlalchemy import select
from simulator.app import create_app
from simulator.jobs import JobStore, JobWorker, JobConflict, QueueFull, jobs
from simulator.registry import Registry
from simulator.storage import Database
from tests.test_registry import record
from tools.state_backup import copy_database

TOKEN="a"*64
HASH="b"*64


@pytest.fixture(params=["sqlite","postgresql"])
def durable_database(request,tmp_path):
    if request.param=="postgresql":
        url=os.environ.get("TEST_POSTGRES_URL")
        if not url:pytest.skip("Set TEST_POSTGRES_URL to run shared-database recovery checks.")
    else:url="sqlite:///"+str(tmp_path/"state.sqlite")
    db=Database(url)
    yield db
    db.close()


def job_store(db,**kwargs):
    # Test namespaces avoid deleting or colliding with anyone else's state.
    return JobStore(db,"t"+uuid.uuid4().hex[:12],HASH,**kwargs)


def test_registry_restart_preserves_live_leases_and_deletions(tmp_path):
    url="sqlite:///"+str(tmp_path/"registry.sqlite")
    clock=[100.]
    first=Registry(database=Database(url),clock=lambda:clock[0])
    first.register(record())
    first.database.close()
    restarted=Registry(database=Database(url),clock=lambda:clock[0])
    assert restarted.search()[0]["instance_count"]==1
    restarted.remove("one");restarted.database.close()
    assert Registry(database=Database(url),clock=lambda:clock[0]).search()==[]


def test_restored_backup_never_resurrects_expired_registrations(tmp_path):
    source=tmp_path/"source.sqlite"
    clock=[100.]
    registry=Registry(database=Database("sqlite:///"+str(source)),clock=lambda:clock[0])
    registry.register(record())
    backup=tmp_path/"backup.sqlite";copy_database(source,backup)
    restored=tmp_path/"restored.sqlite";copy_database(backup,restored)
    assert Registry(database=Database("sqlite:///"+str(restored)),clock=lambda:101.).search()
    assert Registry(database=Database("sqlite:///"+str(restored)),clock=lambda:113.).search()==[]
    with pytest.raises(FileExistsError):copy_database(source,backup)


def test_registry_namespaces_have_independent_records(durable_database):
    name=uuid.uuid4().hex
    primary=Registry(database=durable_database,namespace=name+"p")
    backup=Registry(database=durable_database,namespace=name+"b")
    primary.register(record());backup.register(record())
    primary.remove("one")
    assert not primary.search() and backup.search()


def test_completed_result_and_idempotency_survive_restart(tmp_path):
    url="sqlite:///"+str(tmp_path/"jobs.sqlite")
    first=JobStore(Database(url),"s1",HASH)
    job_id=first.submit({"example":1},"request-key",TOKEN)
    first.database.close()
    restarted=JobStore(Database(url),"s1",HASH)
    assert JobWorker(restarted,lambda body:({"service_id":"s1","result":body},200)).run_one()
    restarted.database.close()
    again=JobStore(Database(url),"s1",HASH)
    assert again.submit({"example":1},"request-key",TOKEN)==job_id
    assert again.get(job_id,TOKEN)["response"]["result"]=={"example":1}
    assert again.get(job_id,"c"*64) is None


def test_expired_claim_is_recovered_and_old_owner_cannot_commit(durable_database):
    clock=[100.]
    store=job_store(durable_database,lease=10,clock=lambda:clock[0])
    job_id=store.submit({"a":1},"request-key",TOKEN)
    old=store.claim()
    clock[0]=105
    assert store.claim() is None
    assert store.renew(job_id,old["owner"])
    clock[0]=116
    new=store.claim()
    assert new["id"]==job_id and new["attempts"]==2 and new["owner"]!=old["owner"]
    assert not store.finish(old,{"result":"stale"},200)
    assert not store.renew(job_id,old["owner"])
    assert store.finish(new,{"result":"recovered"},200)
    assert store.get(job_id,TOKEN)["response"]=={"result":"recovered"}


def test_idempotency_body_and_capability_must_match(durable_database):
    store=job_store(durable_database)
    job_id=store.submit({"a":1},"request-key",TOKEN)
    assert store.submit({"a":1},"request-key",TOKEN)==job_id
    with pytest.raises(JobConflict):store.submit({"a":2},"request-key",TOKEN)
    with pytest.raises(JobConflict):store.submit({"a":1},"request-key","c"*64)
    with durable_database.transaction() as connection:
        record_value=connection.execute(select(jobs).where(jobs.c.id==job_id)).mappings().one()
    assert TOKEN not in json.dumps(dict(record_value))


def test_retained_results_also_have_a_storage_capacity_bound(durable_database):
    store=job_store(durable_database,max_records=1)
    store.submit({},"request-key",TOKEN)
    JobWorker(store,lambda _:({"ok":True},200)).run_one()
    with pytest.raises(QueueFull):store.submit({},"another-key",TOKEN)


def test_attempt_limit_and_retention(durable_database):
    clock=[100.]
    store=job_store(durable_database,lease=1,retention=20,max_attempts=2,capacity=1,clock=lambda:clock[0])
    job_id=store.submit({"a":1},"request-key",TOKEN)
    with pytest.raises(QueueFull):store.submit({},"other-key",TOKEN)
    store.claim();clock[0]=102;store.claim();clock[0]=104
    assert store.claim() is None
    failed=store.get(job_id,TOKEN)
    assert failed["status"]=="failed" and failed["response_status"]==503
    clock[0]=125
    assert store.get(job_id,TOKEN) is None
    assert store.submit({"a":1},"request-key",TOKEN)!=job_id


def test_dataset_change_is_an_explicit_failure(tmp_path):
    db=Database("sqlite:///"+str(tmp_path/"jobs.sqlite"))
    old=JobStore(db,"s1",HASH)
    job_id=old.submit({},"request-key",TOKEN)
    new=JobStore(db,"s1","c"*64)
    def must_not_execute(_):raise AssertionError("Old requests must not silently use new prices")
    JobWorker(new,must_not_execute).run_one()
    assert new.get(job_id,TOKEN)["response"]["error"]["code"]=="dataset_changed"


def test_transient_failure_retries_are_bounded(durable_database):
    clock=[100.]
    store=job_store(durable_database,clock=lambda:clock[0],max_attempts=2)
    job_id=store.submit({},"request-key",TOKEN)
    worker=JobWorker(store,lambda body:({"error":{"message":"temporarily unavailable"}},503))
    assert worker.run_one()
    assert store.get(job_id,TOKEN)["status"]=="queued"
    assert not worker.run_one()
    clock[0]=103
    assert worker.run_one()
    assert store.get(job_id,TOKEN)["status"]=="failed"
    assert store.get(job_id,TOKEN)["attempts"]==2


def test_multiple_workers_do_not_claim_one_job_twice(durable_database):
    store=job_store(durable_database)
    for i in range(20):store.submit({"i":i},f"request-{i}",TOKEN)
    def work(_):
        job=store.claim()
        if job:
            assert store.finish(job,{"ok":True},200)
            return job["id"]
    with ThreadPoolExecutor(max_workers=8) as pool:
        results=[value for value in pool.map(work,range(24)) if value]
    assert len(results)==len(set(results))==20


def test_independent_replica_connections_coordinate_claims(durable_database):
    first=job_store(durable_database)
    other_database=Database(durable_database.engine.url.render_as_string(hide_password=False))
    second=JobStore(other_database,first.service,HASH)
    try:
        for i in range(24):first.submit({"i":i},f"request-{i}",TOKEN)
        def work(i):
            store=first if i%2 else second
            job=store.claim()
            if job:
                assert store.finish(job,{"ok":True},200)
                return job["id"]
        with ThreadPoolExecutor(max_workers=8) as pool:
            values=[value for value in pool.map(work,range(30)) if value]
        assert len(values)==len(set(values))==24
    finally:other_database.close()


def test_killed_worker_leaves_recoverable_work(tmp_path):
    url="sqlite:///"+str(tmp_path/"jobs.sqlite")
    store=JobStore(Database(url),"s1",HASH,lease=.3)
    job_id=store.submit({"a":1},"request-key",TOKEN)
    marker=tmp_path/"claimed"
    script="""
import sys,time
from pathlib import Path
from simulator.storage import Database
from simulator.jobs import JobStore
store=JobStore(Database(sys.argv[1]),'s1','b'*64,lease=.3)
job=store.claim()
Path(sys.argv[2]).write_text(job['id'])
time.sleep(600)
"""
    env={key:value for key,value in os.environ.items() if key not in ("ALPHA_VANTAGE_API_KEY","DATABASE_URL")}
    env["PYTHONPATH"]=str(Path(__file__).resolve().parents[1]/"backend")
    process=subprocess.Popen([sys.executable,"-c",script,url,str(marker)],env=env)
    try:
        deadline=time.monotonic()+5
        while not marker.exists():
            assert process.poll() is None and time.monotonic()<deadline
            time.sleep(.02)
        process.kill();process.wait(timeout=5)
        assert marker.read_text()==job_id
        time.sleep(.35)
        restarted=JobStore(Database(url),"s1",HASH,lease=.3)
        assert JobWorker(restarted,lambda body:({"result":body},200)).run_one()
        assert restarted.get(job_id,TOKEN)["status"]=="completed"
        assert restarted.get(job_id,TOKEN)["attempts"]==2
    finally:
        if process.poll() is None:process.kill();process.wait(timeout=5)


def test_job_api_is_private_and_preserves_sync_contract(dataset,portfolio,tmp_path):
    app=create_app({"TESTING":True,"COMPONENT":"s2","DATA_PATH":str(dataset.path),"START_PUBLISHER":False,
                    "DATABASE_URL":"sqlite:///"+str(tmp_path/"api.sqlite")})
    client=app.test_client()
    body={"portfolio":portfolio,"start":"2025-01-01","end":"2025-01-06"}
    headers={"X-Job-Token":TOKEN,"Idempotency-Key":"request-key"}
    assert client.post("/api/jobs",json=body).status_code==401
    accepted=client.post("/api/jobs",json=body,headers=headers)
    assert accepted.status_code==202
    job_id=accepted.json["job_id"]
    assert client.get("/api/jobs/"+job_id).status_code==404
    assert client.get("/api/jobs/"+job_id,headers={"X-Job-Token":"c"*64}).status_code==404
    assert app.extensions["job_worker"].run_one()
    completed=client.get("/api/jobs/"+job_id,headers=headers).json
    assert completed["response"]==client.post("/api/analyze",json=body).json
    assert client.post("/api/jobs",json=body,headers=headers).json["job_id"]==job_id
    body["portfolio"]["capital"]=-1
    headers["Idempotency-Key"]="invalid-key"
    invalid_id=client.post("/api/jobs",json=body,headers=headers).json["job_id"]
    app.extensions["job_worker"].run_one()
    assert client.get("/api/jobs/"+invalid_id,headers=headers).json["response_status"]==422
