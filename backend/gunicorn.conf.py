import os

bind = "0.0.0.0:" + os.getenv("PORT", "8000")
# Each container owns one publisher/worker process. PostgreSQL permits shared
# durable job claiming across analytical replicas; each replica has its own ID.
workers = 1
threads = 16
timeout = 30
graceful_timeout = 10
accesslog = "-"
errorlog = "-"


def worker_exit(server, worker):
    app = worker.wsgi
    if hasattr(app, "extensions") and "job_worker" in app.extensions:
        app.extensions["job_worker"].stop()
    if hasattr(app, "extensions") and "publisher" in app.extensions:
        app.extensions["publisher"].stop()
