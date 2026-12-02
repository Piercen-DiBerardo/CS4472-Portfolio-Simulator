"""Import Alpha Vantage daily raw closes. Synthetic generation is for tests only.

The online path is opt-in and reads its key only from ALPHA_VANTAGE_API_KEY.
Neither services nor the browser use the provider API at request time.
"""
import argparse
import csv
from datetime import date, datetime, timezone
import hashlib
import io
import json
import math
import os
import re
from pathlib import Path
import sys
import time
from urllib.parse import urlencode
from urllib.request import urlopen
from urllib.error import HTTPError, URLError

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools.settings import read_settings


def write_snapshot(rows, destination, metadata):
    destination = Path(destination)
    if not rows:
        raise ValueError("No data remains in the selected year. No snapshot was written.")
    # Validate the entire candidate before changing a user's existing snapshot.
    seen = set()
    for symbol, day, close, currency in rows:
        if (symbol, day) in seen:
            raise ValueError(f"Duplicate observation for {symbol} on {day}.")
        seen.add((symbol, day))
        if not symbol or date.fromisoformat(day).isoformat() != day or currency != metadata["currency"]:
            raise ValueError("Invalid symbol, date, or inconsistent currency.")
        if int(day[:4]) != metadata["year"] or not math.isfinite(float(close)) or float(close) <= 0:
            raise ValueError("Imported daily closes must be finite and positive and belong to the requested year.")
    stream = io.StringIO(newline="")
    writer = csv.writer(stream, lineterminator="\n")
    writer.writerow(["symbol", "date", "close", "currency"])
    writer.writerows(sorted(rows))
    content = stream.getvalue().encode()
    manifest = {**metadata, "sha256": hashlib.sha256(content).hexdigest(), "price_basis": "raw daily close",
                "created_at": datetime.now(timezone.utc).isoformat(), "row_count": len(rows)}
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_bytes(content)
    destination.with_suffix(".meta.json").write_text(json.dumps(manifest, indent=2) + "\n")
    return manifest


def redact_text(text, redactions=()):
    for secret in redactions:
        if secret:
            text = text.replace(secret, "[REDACTED]")
    # Also cover key-bearing links when reading someone else's downloaded error file.
    return re.sub(r"(?i)([?&]apikey=)[^&\s\"'<>]+", r"\1[REDACTED]", text)


def provider_failure(data, redactions=(), status=None, headers=None):
    """Show provider evidence verbatim apart from credential redaction; do not classify it."""
    configured = (os.environ.get("ALPHA_VANTAGE_API_KEY"), read_settings().get("ALPHA_VANTAGE_API_KEY"))
    secrets = (*redactions, *configured)
    def safe(value):
        if isinstance(value, str):
            return redact_text(value, secrets)
        if isinstance(value, dict):
            return {redact_text(str(k), secrets): safe(v) for k, v in value.items()}
        if isinstance(value, list):
            return [safe(v) for v in value]
        return value
    lines = ["Alpha Vantage returned no daily history."]
    if status is not None:
        lines.append(f"HTTP status: {status}")
    # Only display reset information when the provider actually supplied it.
    if headers:
        for name in ("Retry-After", "X-RateLimit-Limit", "X-RateLimit-Remaining", "X-RateLimit-Reset"):
            if headers.get(name) is not None:
                lines.append(f"{name}: {redact_text(str(headers[name]), secrets)}")
    lines.extend(["Provider response (API keys redacted):", json.dumps(safe(data), indent=2, ensure_ascii=False)])
    return "\n".join(lines)


def read_alpha(text, symbol, year, currency):
    rows = []
    if text.lstrip().startswith("{"):
        data = json.loads(text)
        prices = data.get("Time Series (Daily)") if isinstance(data, dict) else None
        if not isinstance(prices, dict):
            raise ValueError(provider_failure(data))
        provider_symbol = data.get("Meta Data", {}).get("2. Symbol")
        if provider_symbol and provider_symbol != symbol:
            raise ValueError("The provider symbol does not match the requested symbol.")
        observations = [(d, fields.get("4. close")) for d, fields in prices.items()]
    else:
        reader = csv.DictReader(io.StringIO(text))
        if not reader.fieldnames or not {"timestamp", "close"}.issubset(reader.fieldnames):
            raise ValueError("Expected Alpha Vantage CSV with timestamp and close columns.")
        observations = [(r["timestamp"], r["close"]) for r in reader]
    for day, close in observations:
        if date.fromisoformat(day).year == year:
            value = float(close)
            if not math.isfinite(value) or value <= 0:
                raise ValueError("Provider history contains an invalid close.")
            rows.append((symbol, day, close, currency))
    if not rows:
        raise ValueError(f"No {year} history was returned for {symbol}.")
    return rows


def fetch_alpha(symbol, outputsize, key, cache_dir, refresh=False, opener=urlopen):
    """Keep each successful provider response so later quota failures are resumable."""
    cache_dir = Path(cache_dir)
    identity = hashlib.sha256(f"TIME_SERIES_DAILY:{symbol}:{outputsize}".encode()).hexdigest()
    path = cache_dir / (identity + ".json")
    if path.exists() and not refresh:
        return path.read_text(), True
    query = urlencode({"function": "TIME_SERIES_DAILY", "symbol": symbol, "outputsize": outputsize, "apikey": key})
    try:
        with opener("https://www.alphavantage.co/query?" + query, timeout=30) as response:
            text = response.read(32 * 1024 * 1024).decode(errors="replace")
            status = getattr(response, "status", None)
            headers = getattr(response, "headers", None)
    except HTTPError as error:
        text = error.read(64 * 1024).decode(errors="replace")
        try:
            data = json.loads(text)
        except ValueError:
            data = {"body": text}
        raise ValueError(provider_failure(data, (key,), error.code, error.headers)) from None
    except (URLError, TimeoutError, OSError) as error:
        detail = redact_text(str(getattr(error, "reason", error)), (key,))
        raise ValueError(f"Provider network request failed: {detail}") from None
    try:
        data = json.loads(text)
    except ValueError:
        raise ValueError(provider_failure({"body": text}, (key,), status, headers)) from None
    prices = data.get("Time Series (Daily)") if isinstance(data, dict) else None
    if not isinstance(prices, dict) or not prices:
        raise ValueError(provider_failure(data, (key,), status, headers))
    provider_symbol = data.get("Meta Data", {}).get("2. Symbol")
    if provider_symbol and provider_symbol != symbol:
        raise ValueError("The provider symbol does not match the requested symbol.")
    # Only retain required price fields, never an arbitrary provider notice or key.
    if any(not isinstance(fields, dict) for fields in prices.values()):
        raise ValueError("Provider history has an invalid observation format.")
    safe = {"Meta Data": {"2. Symbol": symbol},
            "Time Series (Daily)": {day: {"4. close": fields.get("4. close")} for day, fields in prices.items()},
            "cached_at": datetime.now(timezone.utc).isoformat()}
    text = json.dumps(safe)
    cache_dir.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".tmp")
    temporary.write_text(text)
    temporary.replace(path)
    return text, False


def paced_opener(interval, opener=urlopen, clock=time.monotonic, sleeper=time.sleep):
    """Space real requests; cache hits never enter this function."""
    next_request = 0.
    def open_request(*args, **kwargs):
        nonlocal next_request
        delay = next_request - clock()
        if delay > 0:
            sleeper(delay)
        next_request = clock() + interval
        return opener(*args, **kwargs)
    return open_request


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    for mode in ("import", "fetch"):
        p = sub.add_parser(mode)
        p.add_argument("--year", type=int, required=True)
        p.add_argument("--currency", required=True, help="Declare the verified common trading currency, e.g. USD.")
        p.add_argument("--output", required=True)
        p.add_argument("--allow-partial", action="store_true", help="Explicitly accept partial-year history (not suitable for full-year QR verification).")
        if mode == "import":
            p.add_argument("--input", action="append", required=True, help="SYMBOL=/path/to/AlphaVantage.json or .csv; repeat per stock")
        else:
            p.add_argument("--symbols", nargs="+", required=True)
            p.add_argument("--outputsize", choices=["compact", "full"], default="full")
            p.add_argument("--cache-dir", default=str(ROOT / "data/private/alpha-cache"))
            p.add_argument("--refresh", action="store_true", help="Explicitly redownload cached stocks; consumes API allowance.")
            p.add_argument("--request-interval", type=float, default=13., help="Seconds between network requests (default 13); cached stocks do not wait.")
    args = parser.parse_args()
    try:
        if args.command in ("import", "fetch"):
            if not 1900 <= args.year <= date.today().year or len(args.currency) != 3 or not args.currency.isalpha() or not args.currency.isupper():
                raise ValueError("Use a valid calendar year and uppercase three-letter currency.")
            rows = []
            if args.command == "import":
                symbols = []
                for item in args.input:
                    symbol, path = item.split("=", 1)
                    symbols.append(symbol)
                    rows.extend(read_alpha(Path(path).read_text(), symbol, args.year, args.currency))
            else:
                key = os.environ.get("ALPHA_VANTAGE_API_KEY") or read_settings().get("ALPHA_VANTAGE_API_KEY")
                if not key:
                    raise ValueError("Set ALPHA_VANTAGE_API_KEY locally before downloading data.")
                symbols = args.symbols
                if len(symbols) != len(set(symbols)):
                    raise ValueError("Specify each symbol only once.")
                if not math.isfinite(args.request_interval) or args.request_interval < 0:
                    raise ValueError("Request interval must be a finite nonnegative number of seconds.")
                opener = paced_opener(args.request_interval)
                for symbol in symbols:
                    text, cached = fetch_alpha(symbol, args.outputsize, key, args.cache_dir, args.refresh, opener=opener)
                    print(f"{symbol}: {'using saved history' if cached else 'download saved'}", flush=True)
                    rows.extend(read_alpha(text, symbol, args.year, args.currency))
            if len(symbols) != len(set(symbols)):
                raise ValueError("Specify each symbol only once.")
            if not args.allow_partial:
                for symbol in symbols:
                    days = sorted(d for s,d,_,_ in rows if s == symbol)
                    if len(days) < 200 or days[0] > f"{args.year}-01-15" or days[-1] < f"{args.year}-12-15":
                        raise ValueError(f"{symbol} has partial-year history. Provide full daily history or explicitly use --allow-partial.")
            manifest = write_snapshot(rows, args.output, {"source": "Alpha Vantage TIME_SERIES_DAILY", "synthetic": False,
                                                        "year": args.year, "currency": args.currency,
                                                        "symbols": symbols, "acquisition": args.command, "partial_year_allowed": args.allow_partial,
                                                        "currency_basis": "Declared by importer; verify exchange/currency before use."})
        print(f"Wrote {manifest['row_count']} observations. SHA256 {manifest['sha256']}")
    except (ValueError, OSError, KeyError) as error:
        parser.exit(1, f"Snapshot not created: {error}\n")


if __name__ == "__main__":
    main()
