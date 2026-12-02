"""Real HTTP lifecycle tests using private ephemeral test servers and fixture prices."""
from contextlib import contextmanager
from concurrent.futures import ThreadPoolExecutor
import json
import threading
import time
from urllib.request import Request,urlopen
from werkzeug.serving import make_server
from simulator.app import create_app
from simulator.lifecycle import LeasePublisher
from tests.test_registry import TOKEN,record


@contextmanager
def server(app):
    http=make_server("127.0.0.1",0,app,threaded=True)
    thread=threading.Thread(target=http.serve_forever,daemon=True)
    thread.start()
    try: yield "http://127.0.0.1:"+str(http.server_port)
    finally: http.shutdown();http.server_close();thread.join(timeout=2)


def get(url):
    with urlopen(url,timeout=2) as response: return json.load(response)


def test_publication_primary_outage_new_registration_and_recovery():
    primary=create_app({"TESTING":True,"COMPONENT":"registry","REGISTRY_TOKEN":TOKEN,"LEASE_TTL":3})
    backup=create_app({"TESTING":True,"COMPONENT":"registry","REGISTRY_TOKEN":TOKEN,"LEASE_TTL":3})
    with server(primary) as p,server(backup) as b:
        publisher=LeasePublisher(record(),[p,b],TOKEN,timeout=.2)
        assert publisher.renew()==[True,True]
        assert get(p+"/api/services")["services"]==get(b+"/api/services")["services"]
        # A network failure at one subscriber must not prevent publication to the other.
        down="http://127.0.0.1:1"
        newcomer=LeasePublisher(record("new","s5"),[down,b],TOKEN,timeout=.2)
        assert newcomer.renew()==[False,True]
        assert {r["service_id"] for r in get(b+"/api/services")["services"]}=={"s1","s5"}
        # Simulate primary losing all memory; a renewal reconstructs live state.
        primary.extensions["registry"].remove("one")
        assert get(p+"/api/services")["services"]==[]
        publisher.renew()
        newcomer.registries=[p,b];newcomer.renew()
        assert get(p+"/api/services")["services"]==get(b+"/api/services")["services"]
        publisher.stop();newcomer.stop()
        assert get(p+"/api/services")["services"]==[]
        assert get(b+"/api/services")["services"]==[]


def test_automatic_renewal_and_crash_expiry():
    registry=create_app({"TESTING":True,"COMPONENT":"registry","REGISTRY_TOKEN":TOKEN,"LEASE_TTL":3})
    with server(registry) as url:
        publisher=LeasePublisher(record(),[url],TOKEN,interval=.15,timeout=.2)
        publisher.start()
        deadline=time.monotonic()+2
        while not get(url+"/api/services")["services"]:
            assert time.monotonic()<deadline
            time.sleep(.02)
        # Model sudden termination: stop renewals without graceful deregistration.
        publisher.stop_event.set();publisher.thread.join(timeout=1)
        deadline=time.monotonic()+4
        while get(url+"/api/services")["services"]:
            assert time.monotonic()<deadline
            time.sleep(.1)


def test_service_publishes_searchable_name_and_reports_same_name(dataset):
    registry = create_app({"TESTING": True, "COMPONENT": "registry", "REGISTRY_TOKEN": TOKEN})
    with server(registry) as registry_url:
        service_url = "http://127.0.0.1:8201"
        service = create_app({
            "TESTING": True, "COMPONENT": "s1", "DATA_PATH": str(dataset.path),
            "REGISTRY_TOKEN": TOKEN, "REGISTRY_URLS": registry_url, "PUBLIC_URL": service_url,
        })
        publisher = service.extensions["publisher"]
        try:
            deadline = time.monotonic() + 2
            while not get(registry_url + "/api/services")["services"]:
                assert time.monotonic() < deadline
                time.sleep(.02)
            results = get(registry_url + "/api/services?q=Portfolio%20Builder")["services"]
            assert len(results) == 1
            assert results[0]["name"] == "Portfolio Builder"
            assert results[0]["url"] == service_url
            assert service.test_client().get("/api/info").json["name"] == results[0]["name"]
            assert b"Portfolio Builder" in service.test_client().get("/").data
        finally:
            publisher.stop()


def test_services_are_http_independent_under_concurrent_requests(dataset,portfolio):
    for sid in ("s1","s2","s3","s4","s5"):
        app=create_app({"TESTING":True,"COMPONENT":sid,"DATA_PATH":str(dataset.path),"START_PUBLISHER":False})
        with server(app) as url:
            body={"symbols":["A","B"],"start":"2025-01-01","end":"2025-01-06"} if sid=="s4" else {"portfolio":portfolio,"start":"2025-01-01","end":"2025-01-06"}
            def send(_):
                req=Request(url+"/api/analyze",data=json.dumps(body).encode(),headers={"Content-Type":"application/json"})
                with urlopen(req,timeout=5) as response: return json.load(response)
            with ThreadPoolExecutor(max_workers=10) as pool:
                results=list(pool.map(send,range(20)))
            assert all(r==results[0] for r in results)
            assert results[0]["service_id"]==sid
