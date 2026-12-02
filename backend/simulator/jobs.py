"""Durable, capability-protected work queue with idempotency and fenced leases.

Execution is at least once. Only the current lease owner can commit a result.
Financial calculations are pure; retrying interrupted work has no trade side effects.
"""
import atexit
import hashlib
import hmac
import json
import logging
import threading
import time
import uuid
from sqlalchemy import MetaData, Table, Column, String, Text, Float, Integer, UniqueConstraint, Index, select, update, delete, func, or_, and_
from sqlalchemy.exc import IntegrityError

log = logging.getLogger(__name__)
metadata = MetaData()
jobs = Table("analysis_jobs", metadata,
    Column("id", String(32), primary_key=True),
    Column("service", String(16), nullable=False),
    Column("key_hash", String(64), nullable=False),
    Column("token_hash", String(64), nullable=False),
    Column("request_hash", String(64), nullable=False),
    Column("dataset_hash", String(64), nullable=False),
    Column("request", Text, nullable=False),
    Column("state", String(16), nullable=False),
    Column("response", Text), Column("response_status", Integer),
    Column("attempts", Integer, nullable=False),
    Column("owner", String(32)), Column("lease_until", Float),
    Column("available_at", Float, nullable=False),
    Column("created_at", Float, nullable=False), Column("updated_at", Float, nullable=False),
    Column("expires_at", Float, nullable=False),
    UniqueConstraint("service", "key_hash"),
)
Index("jobs_ready", jobs.c.service, jobs.c.state, jobs.c.available_at)


class JobConflict(Exception): pass
class QueueFull(Exception): pass


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


class JobStore:
    def __init__(self, database, service, dataset_hash, lease=30., retention=86400., max_attempts=3, capacity=1000, max_records=5000, clock=time.time):
        self.database, self.service, self.dataset_hash = database, service, dataset_hash
        self.lease, self.retention, self.max_attempts, self.capacity, self.clock = lease, retention, max_attempts, capacity, clock
        self.max_records = max_records
        database.create_tables(metadata)

    def submit(self, body, key, token):
        serialized = json.dumps(body, sort_keys=True, separators=(",", ":"), allow_nan=False)
        fingerprint = digest(serialized + self.dataset_hash)
        key_hash, token_hash = digest(key), digest(token)
        now = self.clock()
        values = dict(id=uuid.uuid4().hex, service=self.service, key_hash=key_hash, token_hash=token_hash,
                      request_hash=fingerprint, dataset_hash=self.dataset_hash, request=serialized, state="queued", attempts=0,
                      available_at=now, created_at=now, updated_at=now, expires_at=now+self.retention)
        def existing(connection):
            record = connection.execute(select(jobs).where(jobs.c.service == self.service, jobs.c.key_hash == key_hash)).mappings().first()
            if record:
                if not hmac.compare_digest(record["token_hash"], token_hash) or record["request_hash"] != fingerprint:
                    raise JobConflict("This request key is already in use. Submit a new analysis request.")
                return record["id"]
        try:
            with self.database.transaction(write=True) as connection:
                self._purge(connection, now)
                prior = existing(connection)
                if prior: return prior
                count = connection.execute(select(func.count()).select_from(jobs).where(jobs.c.service == self.service,
                                             jobs.c.state.in_(["queued", "running"]))).scalar_one()
                total = connection.execute(select(func.count()).select_from(jobs).where(jobs.c.service == self.service)).scalar_one()
                if count >= self.capacity or total >= self.max_records: raise QueueFull()
                connection.execute(jobs.insert().values(**values))
            return values["id"]
        except IntegrityError:
            # Simultaneous duplicate submissions race on the unique idempotency key.
            with self.database.transaction() as connection:
                prior = existing(connection)
                if prior: return prior
            raise

    def _purge(self, connection, now):
        connection.execute(delete(jobs).where(jobs.c.service == self.service, jobs.c.expires_at <= now,
                                              jobs.c.state.in_(["completed", "failed"])))

    def get(self, job_id, token):
        with self.database.transaction() as connection:
            record = connection.execute(select(jobs).where(jobs.c.id == job_id, jobs.c.service == self.service)).mappings().first()
        if not record or not hmac.compare_digest(record["token_hash"], digest(token)):
            return None
        if record["expires_at"] <= self.clock() and record["state"] in ("completed", "failed"):
            return None
        result = {"job_id": record["id"], "status": record["state"], "attempts": record["attempts"],
                  "created_at": record["created_at"], "expires_at": record["expires_at"]}
        if record["response"] is not None:
            result["response"] = json.loads(record["response"])
            result["response_status"] = record["response_status"]
        return result

    def claim(self):
        now = self.clock()
        ready = and_(jobs.c.service == self.service, or_(
            and_(jobs.c.state == "queued", jobs.c.available_at <= now),
            and_(jobs.c.state == "running", jobs.c.lease_until <= now)))
        with self.database.transaction(write=True) as connection:
            self._purge(connection, now)
            # An interrupted final attempt becomes a visible terminal failure.
            connection.execute(update(jobs).where(ready, jobs.c.attempts >= self.max_attempts).values(
                state="failed", owner=None, lease_until=None, updated_at=now, expires_at=now+self.retention,
                response=json.dumps({"error": {"code":"retry_limit", "message":"Analysis could not finish after recovery attempts. Please run it again.", "fields":[]}}),
                response_status=503))
            statement = select(jobs).where(ready, jobs.c.attempts < self.max_attempts).order_by(jobs.c.created_at, jobs.c.id).limit(1)
            if self.database.dialect == "postgresql": statement = statement.with_for_update(skip_locked=True)
            record = connection.execute(statement).mappings().first()
            if not record: return None
            owner = uuid.uuid4().hex
            connection.execute(update(jobs).where(jobs.c.id == record["id"]).values(
                state="running", owner=owner, lease_until=now+self.lease, attempts=record["attempts"]+1, updated_at=now))
            return {**record, "owner": owner, "attempts": record["attempts"]+1, "body": json.loads(record["request"])}

    def renew(self, job_id, owner):
        now = self.clock()
        with self.database.transaction(write=True) as connection:
            return connection.execute(update(jobs).where(jobs.c.id == job_id, jobs.c.service == self.service,
                    jobs.c.state == "running", jobs.c.owner == owner, jobs.c.lease_until > now).values(
                    lease_until=now+self.lease, updated_at=now)).rowcount == 1

    def finish(self, job, response, status):
        now = self.clock()
        with self.database.transaction(write=True) as connection:
            return connection.execute(update(jobs).where(jobs.c.id == job["id"], jobs.c.service == self.service,
                    jobs.c.state == "running", jobs.c.owner == job["owner"], jobs.c.lease_until > now).values(
                    state="completed" if status < 400 else "failed", response=json.dumps(response, allow_nan=False),
                    response_status=status, owner=None, lease_until=None, updated_at=now, expires_at=now+self.retention)).rowcount == 1

    def retry(self, job):
        now = self.clock()
        if job["attempts"] >= self.max_attempts:
            return self.finish(job, {"error":{"code":"retry_limit","message":"Analysis could not finish after recovery attempts. Please run it again.","fields":[]}}, 503)
        with self.database.transaction(write=True) as connection:
            return connection.execute(update(jobs).where(jobs.c.id == job["id"], jobs.c.service == self.service,
                    jobs.c.state == "running", jobs.c.owner == job["owner"], jobs.c.lease_until > now).values(
                    state="queued", owner=None, lease_until=None, available_at=now + min(2 ** job["attempts"], 30), updated_at=now)).rowcount == 1


class JobWorker:
    def __init__(self, store, execute, poll=.1):
        self.store, self.execute, self.poll = store, execute, poll
        self.stopping = threading.Event()
        self.thread = None

    def run_one(self):
        job = self.store.claim()
        if job is None: return False
        done = threading.Event()
        def heartbeat():
            while not done.wait(self.store.lease / 3):
                try:
                    if not self.store.renew(job["id"], job["owner"]): return
                except Exception:
                    log.warning("Job lease renewal failed; only its current owner may commit a result")
        guard = threading.Thread(target=heartbeat, daemon=True, name="job-lease")
        guard.start()
        try:
            if job["dataset_hash"] != self.store.dataset_hash:
                self.store.finish(job, {"error":{"code":"dataset_changed","message":"The historical dataset changed before this analysis finished. Please run it again.","fields":[]}}, 409)
            else:
                response, status = self.execute(job["body"])
                if status >= 500: self.store.retry(job)
                else: self.store.finish(job, response, status)
        except Exception:
            # No request body, capability token, connection URL, or raw exception is logged.
            log.warning("Analysis attempt failed; durable retry scheduled")
            self.store.retry(job)
        finally:
            done.set(); guard.join(timeout=1)
        return True

    def _run(self):
        while not self.stopping.is_set():
            try:
                if self.run_one(): continue
            except Exception:
                log.warning("Job storage temporarily unavailable; pending work remains in durable storage")
            self.stopping.wait(self.poll)

    def start(self):
        self.thread = threading.Thread(target=self._run, name="analysis-worker", daemon=True)
        self.thread.start()
        atexit.register(self.stop)

    def stop(self):
        self.stopping.set()
        if self.thread: self.thread.join(timeout=2)
        # Running work is not falsely acknowledged; an unfinished lease expires.
