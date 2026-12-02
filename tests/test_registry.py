from simulator.registry import Registry
from simulator.app import create_app
from simulator.domain import InputError
import pytest

TOKEN="test-only-token-not-a-real-secret-12345"


def record(instance="one",sid="s1",url="http://127.0.0.1:8201"):
    return {"instance_id":instance,"service_id":sid,"name":"Portfolio Builder","description":"Validate a portfolio","url":url}


def test_expiry_renewal_and_multiple_instances():
    clock=[0.]
    registry=Registry(ttl=12,clock=lambda:clock[0])
    registry.register(record());registry.register(record("two"))
    assert registry.search()[0]["instance_count"]==2
    clock[0]=10;registry.register(record("two"))
    clock[0]=13
    assert registry.search()[0]["instance_count"]==1
    assert registry.search("BUILD")
    assert not registry.search("unknown")
    clock[0]=23
    assert registry.search()==[]


def test_registry_auth_and_idempotent_removal():
    client=create_app({"TESTING":True,"COMPONENT":"registry","REGISTRY_TOKEN":TOKEN}).test_client()
    assert client.put("/api/instances",json=record()).status_code==401
    headers={"Authorization":"Bearer "+TOKEN}
    assert client.put("/api/instances",json=record(),headers=headers).status_code==200
    assert len(client.get("/api/services").json["services"])==1
    assert client.delete("/api/instances/one",headers=headers).status_code==204
    assert client.delete("/api/instances/one",headers=headers).status_code==204
    assert client.get("/api/services").json["services"]==[]


@pytest.mark.parametrize("url",["javascript:alert(1)","file:///etc/passwd","https://user:pass@example.com","http://", "https://example.com?secret=1"])
def test_registry_rejects_unsafe_metadata(url):
    with pytest.raises(InputError): Registry().register(record(url=url))


def test_registry_requires_secret():
    with pytest.raises(ValueError): create_app({"TESTING":True,"COMPONENT":"registry","REGISTRY_TOKEN":""})
