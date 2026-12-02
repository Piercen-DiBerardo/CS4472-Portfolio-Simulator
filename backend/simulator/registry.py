"""Durable lease registry; producers renew independently at both subscribers."""
import time
import json
from urllib.parse import urlsplit
from sqlalchemy import MetaData, Table, Column, String, Text, Float, select, delete
from .domain import InputError, issue
from .storage import Database

metadata = MetaData()
instances = Table("registry_instances", metadata,
    Column("namespace", String(64), primary_key=True),
    Column("instance_id", String(128), primary_key=True),
    Column("record", Text, nullable=False),
    Column("expires_at", Float, nullable=False),
)


class Registry:
    def __init__(self, ttl=12., clock=time.time, database=None, namespace="registry"):
        self.ttl, self.clock = ttl, clock
        self.database = database or Database("sqlite://")
        self.namespace = namespace
        self.database.create_tables(metadata)

    def register(self, body):
        if not isinstance(body, dict):
            raise InputError([issue("registration", "Provide a registration object.")])
        errors = []
        limits = {"instance_id": 128, "service_id": 16, "name": 100, "description": 500, "url": 2048}
        for key, limit in limits.items():
            if not isinstance(body.get(key), str) or not 1 <= len(body[key]) <= limit:
                errors.append(issue(key, f"Provide text between 1 and {limit} characters."))
        if errors:
            raise InputError(errors)
        if body["service_id"] not in ("s1", "s2", "s3", "s4", "s5"):
            errors.append(issue("service_id", "Unknown project service."))
        try:
            url = urlsplit(body["url"])
            if url.scheme not in ("http", "https") or not url.hostname or url.username or url.password or url.query or url.fragment:
                raise ValueError()
        except ValueError:
            errors.append(issue("url", "Provide an HTTP(S) service URL without credentials, query, or fragment."))
        if errors:
            raise InputError(errors)
        values = {"namespace": self.namespace, "instance_id": body["instance_id"],
                  "record": json.dumps({key: body[key] for key in limits}), "expires_at": self.clock() + self.ttl}
        with self.database.transaction(write=True) as connection:
            connection.execute(self.database.upsert(instances, values, ["namespace", "instance_id"],
                               {"record": values["record"], "expires_at": values["expires_at"]}))

    def remove(self, instance_id):
        with self.database.transaction(write=True) as connection:
            return connection.execute(delete(instances).where(instances.c.namespace == self.namespace,
                                                             instances.c.instance_id == instance_id)).rowcount > 0

    def search(self, query=""):
        with self.database.transaction(write=True) as connection:
            now = self.clock()
            connection.execute(delete(instances).where(instances.c.namespace == self.namespace, instances.c.expires_at <= now))
            records = connection.execute(select(instances.c.record).where(instances.c.namespace == self.namespace,
                                                                          instances.c.expires_at > now)).scalars().all()
            groups = {}
            for serialized in records:
                record = json.loads(serialized)
                sid = record["service_id"]
                # The instance list supports deployments with different URLs as well as
                # a shared load-balanced URL. Do not accidentally discard live replicas.
                groups.setdefault(sid, []).append(record)
            result = []
            for sid, records in sorted(groups.items()):
                records.sort(key=lambda r: r["instance_id"])
                record = records[0]
                if query.casefold() not in (sid + " " + record["name"] + " " + record["description"]).casefold():
                    continue
                result.append({k: record[k] for k in ("service_id", "name", "description", "url")} | {
                    "instance_count": len(records), "urls": sorted({r["url"] for r in records}),
                })
            return result
