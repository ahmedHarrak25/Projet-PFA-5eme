"""Migrate SQLite schema safely (idempotent, dry-run, backup).

Usage (from project root):
  python scripts/migrate_db.py --dry-run
  python scripts/migrate_db.py
  python scripts/migrate_db.py --db-url sqlite:///./data/iot_platform.db --backup ./data/iot_platform.backup.db
"""

from __future__ import annotations

import argparse
import json
import os
import sqlite3
import sys
from pathlib import Path

from sqlalchemy import create_engine, text

# Allow running as `python scripts/migrate_db.py` from project root.
ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.app.core.config import settings
from backend.app.db.migrations import backup_sqlite_db, get_schema_status, run_migrations_safe


def _sqlite_path_from_url(database_url: str) -> Path | None:
    prefix = "sqlite:///"
    if not database_url.startswith(prefix):
        return None
    path = Path(database_url[len(prefix):])
    if not path.is_absolute():
        path = Path.cwd() / path
    return path


def _counts(db_path: Path) -> dict[str, int]:
    conn = sqlite3.connect(str(db_path))
    try:
        out: dict[str, int] = {}
        for table in ["devices", "measurements", "alert_rules", "alerts"]:
            exists = conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name=?", (table,)
            ).fetchone()
            if not exists:
                continue
            out[table] = int(conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0])
        return out
    finally:
        conn.close()


def _sample_ids(db_path: Path) -> dict[str, list[int]]:
    conn = sqlite3.connect(str(db_path))
    try:
        out: dict[str, list[int]] = {}
        for table in ["devices", "measurements", "alert_rules", "alerts"]:
            exists = conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name=?", (table,)
            ).fetchone()
            if not exists:
                continue
            rows = conn.execute(f"SELECT id FROM {table} ORDER BY id LIMIT 5").fetchall()
            out[table] = [int(r[0]) for r in rows]
        return out
    finally:
        conn.close()


def main() -> int:
    parser = argparse.ArgumentParser(description="Migrate PFA SQLite schema (idempotent).")
    parser.add_argument("--db-url", default=os.getenv("DATABASE_URL", settings.database_url), help="SQLAlchemy SQLite URL")
    parser.add_argument("--dry-run", action="store_true", help="Apply migration in a transaction then roll back")
    parser.add_argument("--backup", default=None, help="Backup destination path (sqlite only). Default: <db>.pre-migrate.bak")
    parser.add_argument("--no-backup", action="store_true", help="Skip backup (not recommended)")
    args = parser.parse_args()

    db_url = args.db_url
    db_path = _sqlite_path_from_url(db_url)
    if db_path is None:
        print("ERROR: only sqlite:/// URLs are supported by this script")
        return 2
    if not db_path.exists():
        print(f"ERROR: DB file not found: {db_path}")
        return 2

    print(f"DB: {db_path}")
    before_counts = _counts(db_path)
    before_samples = _sample_ids(db_path)
    print("Before counts:", json.dumps(before_counts, ensure_ascii=False))
    print("Before sample IDs:", json.dumps(before_samples, ensure_ascii=False))

    backup_path = None
    if not args.no_backup:
        backup_path = Path(args.backup) if args.backup else db_path.with_suffix(db_path.suffix + ".pre-migrate.bak")
        if backup_path.exists() and not args.dry_run:
            # Do not overwrite an existing backup file silently.
            stamp = datetime_stamp()
            backup_path = backup_path.with_name(backup_path.stem + f".{stamp}" + backup_path.suffix)
        created = backup_sqlite_db(db_url, backup_path)
        print(f"Backup created: {created}")

    connect_args = {"check_same_thread": False} if db_url.startswith("sqlite") else {}
    engine = create_engine(db_url, connect_args=connect_args, future=True)

    before_status = get_schema_status(engine)
    print("Before status:", json.dumps(before_status, ensure_ascii=False, default=str))

    report = run_migrations_safe(engine, dry_run=args.dry_run, backup_path=str(backup_path) if backup_path else None)
    print("Migration report:", json.dumps(report.to_dict(), ensure_ascii=False))

    after_status = get_schema_status(engine)
    print("After status:", json.dumps(after_status, ensure_ascii=False, default=str))

    after_counts = _counts(db_path)
    after_samples = _sample_ids(db_path)
    print("After counts:", json.dumps(after_counts, ensure_ascii=False))
    print("After sample IDs:", json.dumps(after_samples, ensure_ascii=False))

    # Basic integrity check
    conn = sqlite3.connect(str(db_path))
    try:
        quick = conn.execute("PRAGMA quick_check").fetchone()[0]
        print(f"PRAGMA quick_check: {quick}")
    finally:
        conn.close()

    # Verification: counts unchanged (migrations are additive/schema-level).
    if before_counts != after_counts and not args.dry_run:
        print("WARNING: row counts changed. Inspect before applying to real DB.")
        return 1

    print("OK")
    return 0


def datetime_stamp() -> str:
    from datetime import datetime

    return datetime.now().strftime("%Y%m%d-%H%M%S")


if __name__ == "__main__":
    raise SystemExit(main())
