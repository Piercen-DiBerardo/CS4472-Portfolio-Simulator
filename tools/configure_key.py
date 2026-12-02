"""Store the provider key locally with hidden input; never print the key."""
from getpass import getpass
import os
from pathlib import Path
import secrets
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools.settings import read_settings


def main():
    key = getpass("Alpha Vantage API key (hidden): ").strip()
    if not key or any(c.isspace() for c in key):
        raise SystemExit("Enter a non-empty key without whitespace.")
    settings = read_settings()
    settings.setdefault("REGISTRY_TOKEN", secrets.token_urlsafe(32))
    settings.setdefault("DATA_FILE", "data/private/prices.csv")
    settings.setdefault("DATA_MANIFEST", "data/private/prices.meta.json")
    settings["ALPHA_VANTAGE_API_KEY"] = key
    target = ROOT / ".env"
    descriptor = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(descriptor, "w") as f:
        f.write("# Local configuration. Never commit this file.\n")
        for name, value in settings.items():
            f.write(f"{name}={value}\n")
    target.chmod(0o600)
    print("Saved the key to the ignored local .env file. No key was displayed.")


if __name__ == "__main__": main()
