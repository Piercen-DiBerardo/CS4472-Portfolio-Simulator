"""Publish authenticated lifecycle renewals to both independent registries."""
import atexit
from concurrent.futures import ThreadPoolExecutor
import json
import logging
import threading
from urllib.request import Request, urlopen
from urllib.error import URLError

log = logging.getLogger(__name__)


class LeasePublisher:
    def __init__(self, metadata, registries, token, interval=3., timeout=1.):
        self.metadata, self.registries, self.token = metadata, registries, token
        self.interval, self.timeout = interval, timeout
        self.stop_event = threading.Event()
        self.thread = None

    def _send(self, registry, delete=False):
        path = "/api/instances/" + self.metadata["instance_id"] if delete else "/api/instances"
        req = Request(registry.rstrip("/") + path,
                      data=None if delete else json.dumps(self.metadata).encode(),
                      method="DELETE" if delete else "PUT",
                      headers={"Authorization": "Bearer " + self.token, "Content-Type": "application/json"})
        try:
            with urlopen(req, timeout=self.timeout) as response:
                response.read(1024)
            return True
        except (URLError, TimeoutError, OSError):
            log.warning("Lifecycle publication failed for registry %s", registry)
            return False

    def renew(self):
        # A down primary must never delay backup renewal beyond the lease deadline.
        with ThreadPoolExecutor(max_workers=max(1, len(self.registries))) as pool:
            return list(pool.map(self._send, self.registries))

    def _run(self):
        while not self.stop_event.is_set():
            self.renew()
            self.stop_event.wait(self.interval)

    def start(self):
        self.thread = threading.Thread(target=self._run, name="lease-publisher", daemon=True)
        self.thread.start()
        atexit.register(self.stop)

    def stop(self):
        if self.stop_event.is_set():
            return
        self.stop_event.set()
        if self.thread:
            self.thread.join(timeout=self.timeout + 2)
        with ThreadPoolExecutor(max_workers=max(1, len(self.registries))) as pool:
            list(pool.map(lambda r: self._send(r, delete=True), self.registries))
