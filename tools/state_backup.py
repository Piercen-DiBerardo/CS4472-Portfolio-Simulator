"""Create a consistent SQLite backup, or restore it to a new state-file location.

Never overwrite an existing database. Point a stopped component at the restored file.
PostgreSQL deployments should use their managed backups or pg_dump/pg_restore.
"""
import argparse
import os
from pathlib import Path
import sqlite3


def copy_database(source, destination):
    source, destination = Path(source).resolve(), Path(destination).resolve()
    if not source.is_file(): raise ValueError("Source database does not exist.")
    destination.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    descriptor = os.open(destination, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    os.close(descriptor)
    try:
        with sqlite3.connect(source.as_uri()+"?mode=ro", uri=True) as src, sqlite3.connect(destination) as target:
            if src.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
                raise ValueError("Source database failed its integrity check.")
            src.backup(target)
            if target.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
                raise ValueError("Copied database failed its integrity check.")
    except BaseException:
        destination.unlink(missing_ok=True)
        raise


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("operation",choices=["backup","restore"])
    parser.add_argument("--source",required=True)
    parser.add_argument("--destination",required=True)
    args=parser.parse_args()
    try:copy_database(args.source,args.destination)
    except (OSError,ValueError,sqlite3.Error):parser.exit(1,"State copy failed. Check paths, permissions, integrity, and that the destination does not exist.\n")
    print("Consistent state copy created. Original database was not changed.")


if __name__=="__main__":main()
