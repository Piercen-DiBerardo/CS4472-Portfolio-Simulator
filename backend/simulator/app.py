"""Flask adapters: one process/container per service or registry."""
from functools import wraps
import hmac
import logging
import math
import os
import re
from pathlib import Path
import uuid
from flask import Flask, jsonify, request, render_template
from werkzeug.exceptions import HTTPException
from sqlalchemy.exc import SQLAlchemyError
from .dataset import Dataset
from .domain import InputError, issue, validate_portfolio, validate_dates, performance, risk, correlation, diversification
from .lifecycle import LeasePublisher
from .registry import Registry
from .storage import Database
from .jobs import JobStore, JobWorker, JobConflict, QueueFull

SERVICES = {
    "s1": ("Portfolio Builder", "Validate stocks and allocations and prepare a reusable portfolio."),
    "s2": ("Portfolio Performance", "Explore historical portfolio values and buy-and-hold returns."),
    "s3": ("Portfolio Risk Analyzer", "Measure daily volatility, annualized volatility, and drawdowns."),
    "s4": ("Stock Correlation Analyzer", "Compare how stock returns move together on common dates."),
    "s5": ("Diversification Analyzer", "Understand concentration and effective holdings in initial allocations."),
}


def create_app(config=None):
    app = Flask(__name__)
    app.config.update(
        COMPONENT=os.getenv("COMPONENT", "s1"),
        DATA_PATH=os.getenv("DATA_PATH", str(Path(__file__).resolve().parents[2] / "data" / "private" / "prices.csv")),
        REGISTRY_TOKEN=os.getenv("REGISTRY_TOKEN", ""),
        REGISTRY_URLS=os.getenv("REGISTRY_URLS", ""),
        PUBLIC_URL=os.getenv("PUBLIC_URL", ""),
        CORS_ORIGINS=os.getenv("CORS_ORIGINS", "http://localhost:3000"),
        LEASE_TTL=float(os.getenv("LEASE_TTL", "12")),
        HEARTBEAT_INTERVAL=float(os.getenv("HEARTBEAT_INTERVAL", "3")),
        DATABASE_URL=os.getenv("DATABASE_URL", ""), STATE_DIR=os.getenv("STATE_DIR", ""),
        REGISTRY_NAMESPACE=os.getenv("REGISTRY_NAMESPACE", "registry"),
        JOB_LEASE=float(os.getenv("JOB_LEASE", "30")),
        JOB_RETENTION=float(os.getenv("JOB_RETENTION", "86400")),
        START_WORKER=None,
        START_PUBLISHER=True, MAX_CONTENT_LENGTH=128 * 1024,
    )
    app.config.update(config or {})
    component = app.config["COMPONENT"]
    if component not in (*SERVICES, "registry"):
        raise ValueError("COMPONENT must be registry or s1 through s5.")
    if not math.isfinite(app.config["LEASE_TTL"]) or not 3 <= app.config["LEASE_TTL"] <= 300:
        raise ValueError("LEASE_TTL must be between 3 and 300 seconds.")
    origins = set(app.config["CORS_ORIGINS"].split(","))

    def state_database():
        url = app.config["DATABASE_URL"]
        if app.testing and "DATABASE_URL" not in (config or {}):
            url = "sqlite://"
        if not url:
            directory = Path(app.config["STATE_DIR"] or Path(__file__).resolve().parents[2] / "data/private/state" / f"{component}-{os.getenv('PORT','8000')}")
            url = "sqlite:///" + str((directory / "state.sqlite").resolve())
        database = Database(url)
        app.extensions["database"] = database
        return database

    @app.after_request
    def headers(response):
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Content-Security-Policy"] = "default-src 'self'; script-src 'self'; style-src 'self'; frame-ancestors 'none'; base-uri 'self'"
        response.headers["Cache-Control"] = "no-store"
        if request.headers.get("Origin") in origins:
            response.headers["Access-Control-Allow-Origin"] = request.headers["Origin"]
            response.headers["Vary"] = "Origin"
            response.headers["Access-Control-Allow-Methods"] = "GET, POST, OPTIONS"
            response.headers["Access-Control-Allow-Headers"] = "Content-Type, Idempotency-Key, X-Job-Token"
        return response

    @app.errorhandler(InputError)
    def bad_input(error):
        return jsonify(error={"code": error.code, "message": "Please check the highlighted inputs.", "fields": error.errors}), 422

    @app.errorhandler(HTTPException)
    def http_error(error):
        return jsonify(error={"code": error.name.lower().replace(" ", "_"), "message": error.description, "fields": []}), error.code

    @app.errorhandler(Exception)
    def unexpected(error):
        app.logger.exception("Unhandled request error")
        return jsonify(error={"code": "internal_error", "message": "The request could not be completed.", "fields": []}), 500

    @app.errorhandler(SQLAlchemyError)
    def storage_unavailable(error):
        app.logger.warning("Durable state storage unavailable")
        return jsonify(error={"code":"storage_unavailable", "message":"Analysis storage is temporarily unavailable. Your accepted requests will resume when it recovers.", "fields":[]}), 503, {"Retry-After":"2"}

    def body():
        value = request.get_json()
        if not isinstance(value, dict):
            raise InputError([issue("request", "Send a JSON object.")])
        return value

    @app.get("/health")
    def health():
        database = app.extensions.get("database")
        if database:
            database.ping()
        return jsonify(status="ok", component=component, instance_id=app.config.get("INSTANCE_ID"))

    if component == "registry":
        token = app.config["REGISTRY_TOKEN"]
        if len(token) < 24:
            raise ValueError("Set REGISTRY_TOKEN to a random secret of at least 24 characters.")
        store = Registry(app.config["LEASE_TTL"], database=state_database(), namespace=app.config["REGISTRY_NAMESPACE"])
        app.extensions["registry"] = store

        def authenticated(fn):
            @wraps(fn)
            def check(*args, **kwargs):
                if not hmac.compare_digest(request.headers.get("Authorization", ""), "Bearer " + token):
                    return jsonify(error={"code": "unauthorized", "message": "Registration requires a valid server token.", "fields": []}), 401
                return fn(*args, **kwargs)
            return check

        @app.get("/api/services")
        def search():
            return jsonify(services=store.search(request.args.get("q", "")[:200]), lease_ttl_seconds=store.ttl)

        @app.put("/api/instances")
        @authenticated
        def register():
            store.register(body())
            return jsonify(status="registered", lease_ttl_seconds=store.ttl)

        @app.delete("/api/instances/<instance_id>")
        @authenticated
        def deregister(instance_id):
            store.remove(instance_id)
            return "", 204

        return app

    dataset = Dataset(app.config["DATA_PATH"])
    app.extensions["dataset"] = dataset
    name, description = SERVICES[component]
    instance_id = uuid.uuid4().hex
    app.config["INSTANCE_ID"] = instance_id

    @app.get("/")
    def standalone():
        # Each service remains usable without the Next.js consumer or another analysis service.
        example = {"portfolio": {"weight_unit": "percent", "currency": dataset.currency, "capital": 10000,
                                  "holdings": [{"symbol": next(iter(dataset.prices)), "weight": 100}]},
                   "start": min(c["first_date"] for c in dataset.catalog),
                   "end": max(c["last_date"] for c in dataset.catalog)}
        if component == "s4":
            example = {"symbols": sorted(dataset.prices)[:2], "start": example["start"], "end": example["end"]}
        return render_template("standalone.html", name=name, description=description, example=example,
                               dataset=dataset.info())

    @app.get("/api/stocks")
    def stocks():
        return jsonify(stocks=dataset.catalog, dataset=dataset.info())

    @app.get("/api/info")
    def info():
        return jsonify(service_id=component, name=name, description=description, dataset=dataset.info(),
                       portfolio_schema_version=1)

    def execute_analysis(value):
        try:
            if component == "s4":
                result = correlation(value, dataset)
            else:
                portfolio = validate_portfolio(value.get("portfolio"), dataset, component != "s5")
                if component == "s1":
                    result = {"portfolio": portfolio.to_json()}
                elif component == "s5":
                    result = diversification(portfolio)
                else:
                    start, end = validate_dates(value)
                    result = (performance if component == "s2" else risk)(portfolio, dataset, start, end)
            # JSON has no Infinity or NaN. Extreme but finite inputs can still overflow calculations.
            def finite(obj):
                if isinstance(obj, float) and not math.isfinite(obj):
                    raise ArithmeticError()
                if isinstance(obj, dict):
                    for child in obj.values(): finite(child)
                if isinstance(obj, list):
                    for child in obj: finite(child)
            finite(result)
        except (ArithmeticError, OverflowError):
            raise InputError([issue("request", "The selected values exceed the supported numeric range. Try smaller amounts or a different period.")])
        return {"service_id":component, "result":result, "dataset":dataset.info()}

    @app.post("/api/analyze")
    def analyze():
        # Legacy synchronous contract remains available for existing clients/tests.
        return jsonify(execute_analysis(body()))

    for setting in ("JOB_LEASE", "JOB_RETENTION"):
        if not math.isfinite(app.config[setting]) or app.config[setting] <= 0:
            raise ValueError(f"{setting} must be a positive finite number of seconds.")
    job_store = JobStore(state_database(), component, dataset.version,
                         lease=app.config["JOB_LEASE"], retention=app.config["JOB_RETENTION"])
    app.extensions["jobs"] = job_store

    def execute_job(value):
        try:
            return execute_analysis(value), 200
        except InputError as error:
            return {"error":{"code":error.code,"message":"Please check the highlighted inputs.","fields":error.errors}}, 422

    worker = JobWorker(job_store, execute_job)
    app.extensions["job_worker"] = worker
    if app.config["START_WORKER"] is True or (app.config["START_WORKER"] is None and not app.testing):
        worker.start()

    def job_token():
        token = request.headers.get("X-Job-Token", "")
        if not re.fullmatch(r"[a-fA-F0-9]{64}", token):
            return None
        return token

    @app.post("/api/jobs")
    def submit_job():
        token = job_token()
        if token is None:
            return jsonify(error={"code":"unauthorized","message":"A private analysis token is required.","fields":[]}), 401
        key = request.headers.get("Idempotency-Key", "")
        if not re.fullmatch(r"[A-Za-z0-9_-]{8,128}", key):
            raise InputError([issue("Idempotency-Key", "Provide a unique request key of 8–128 letters, digits, hyphens, or underscores.")])
        try:
            job_id = job_store.submit(body(), key, token)
        except JobConflict as error:
            return jsonify(error={"code":"request_conflict","message":str(error),"fields":[]}), 409
        except QueueFull:
            return jsonify(error={"code":"queue_full","message":"The service is busy. Please try again shortly.","fields":[]}), 503, {"Retry-After":"2"}
        except ValueError:
            raise InputError([issue("request", "Request numbers must be finite JSON values.")])
        return jsonify(job_id=job_id, status=job_store.get(job_id, token)["status"]), 202

    @app.get("/api/jobs/<job_id>")
    def job_status(job_id):
        token = job_token()
        record = job_store.get(job_id, token) if token is not None and re.fullmatch(r"[a-f0-9]{32}", job_id) else None
        if record is None:
            return jsonify(error={"code":"job_not_found","message":"This analysis is unavailable or has expired. Please run it again.","fields":[]}), 404
        return jsonify(record)

    registries = [r.strip() for r in app.config["REGISTRY_URLS"].split(",") if r.strip()]
    if registries and app.config["START_PUBLISHER"]:
        if not app.config["PUBLIC_URL"] or len(app.config["REGISTRY_TOKEN"]) < 24:
            raise ValueError("Registration requires PUBLIC_URL and REGISTRY_TOKEN.")
        interval = app.config["HEARTBEAT_INTERVAL"]
        if not math.isfinite(interval) or not 0 < interval < app.config["LEASE_TTL"] / 2:
            raise ValueError("Heartbeat interval must be positive and less than half the lease TTL.")
        publisher = LeasePublisher({"service_id": component, "instance_id": instance_id, "name": name,
                                    "description": description, "url": app.config["PUBLIC_URL"]},
                                   registries, app.config["REGISTRY_TOKEN"], interval=interval)
        app.extensions["publisher"] = publisher
        publisher.start()
    return app
