"""Versioned, read-only daily close snapshots shared at build time, not over HTTP."""
import csv
from datetime import date
import hashlib
import json
import math
from pathlib import Path


class Dataset:
    def __init__(self, path):
        path = Path(path)
        self.path = path
        content = path.read_bytes()
        self.version = hashlib.sha256(content).hexdigest()
        self.metadata = json.loads(path.with_suffix(".meta.json").read_text())
        if self.metadata.get("sha256") != self.version:
            raise ValueError("Dataset manifest hash does not match the price snapshot.")
        self.currency = self.metadata["currency"]
        self.prices, recorded = {}, {}
        self.excluded_rows = 0
        seen = set()
        with path.open(newline="") as f:
            reader = csv.DictReader(f)
            if reader.fieldnames != ["symbol", "date", "close", "currency"]:
                raise ValueError("Expected CSV columns: symbol,date,close,currency")
            for row in reader:
                s, d = row["symbol"], row["date"]
                if not s or len(s) > 32 or date.fromisoformat(d).isoformat() != d:
                    raise ValueError("Invalid symbol/date in dataset.")
                if row["currency"] != self.currency or int(d[:4]) != self.metadata["year"]:
                    raise ValueError("Dataset must contain one stated currency and year.")
                if (s, d) in seen:
                    raise ValueError(f"Duplicate price row for {s} on {d}.")
                seen.add((s, d))
                recorded.setdefault(s, []).append(d)
                self.prices.setdefault(s, {})
                try:
                    value = float(row["close"])
                except (TypeError, ValueError):
                    value = float("nan")
                if math.isfinite(value) and value > 0:
                    self.prices[s][d] = value
                else:
                    self.excluded_rows += 1
        if not self.prices:
            raise ValueError("Dataset contains no stocks.")
        self.catalog = [{"symbol": s, "first_date": min(ds), "last_date": max(ds),
                         "valid_price_count": len(self.prices[s])} for s, ds in sorted(recorded.items())]

    def info(self):
        return {**self.metadata, "sha256": self.version, "excluded_price_rows": self.excluded_rows,
                "stock_count": len(self.prices)}
