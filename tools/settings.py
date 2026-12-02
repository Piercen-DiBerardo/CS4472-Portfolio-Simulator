"""Read simple local KEY=value settings without executing shell expressions."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def read_settings(path=ROOT / ".env"):
    values = {}
    if Path(path).exists():
        for line in Path(path).read_text().splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            values[key.strip()] = value.strip().strip("\"'")
    return values
