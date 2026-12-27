# =============================================================================
# migrations.py — SQLite schema migrations (idempotent, versioned)
# -----------------------------------------------------------------------------
# - Adds missing columns/tables without deleting existing data.
# - Tracks applied versions in schema_migrations + PRAGMA user_version.
# - Supports dry-run and pre-migration backup (SQLite backup API).
# =============================================================================

from __future__ import annotations

import json
import sqlite3
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from sqlalchemy import text
from sqlalchemy.engine import Engine

LATEST_SCHEMA_VERSION = 2


@dataclass
class MigrationReport:
    current_version: int = 0
    target_version: int = LATEST_SCHEMA_VERSION
    applied: list[int] = field(default_factory=list)
    skipped: list[int] = field(default_factory=list)
    dry_run: bool = False
    backup_path: str | None = None
    notes: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "current_version": self.current_version,
            "target_version": self.target_version,
            "applied": self.applied,
            "skipped": self.skipped,
            "dry_run": self.dry_run,
            "backup_path": self.backup_path,
            "notes": self.notes,
        }


def _utcnow_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _sqlite_path_from_url(database_url: str) -> Path | None:
    prefix = "sqlite:///"
    if not database_url.startswith(prefix):
        return None
    raw = database_url[len(prefix):]
    path = Path(raw)
    if not path.is_absolute():
        path = Path.cwd() / path
    return path


def backup_sqlite_db(database_url: str, backup_path: str | Path) -> Path:
    """Backup SQLite DB using sqlite3 backup API (safe when source is quiet)."""
    src = _sqlite_path_from_url(database_url)
    if src is None:
        raise ValueError("Backup supported only for sqlite:/// URLs")
    if not src.exists():
        raise FileNotFoundError(f"Database not found: {src}")
    dest = Path(backup_path)
    if not dest.is_absolute():
        dest = Path.cwd() / dest
    dest.parent.mkdir(parents=True, exist_ok=True)
    src_conn = sqlite3.connect(f"file:{src.as_posix()}?mode=ro", uri=True)
    dest_conn = sqlite3.connect(str(dest))
    try:
        src_conn.backup(dest_conn)
    finally:
        dest_conn.close()
        src_conn.close()
    return dest


def _table_exists(conn, table: str) -> bool:
    row = conn.execute(
        text("SELECT name FROM sqlite_master WHERE type='table' AND name=:name"),
        {"name": table},
    ).fetchone()
    return row is not None


def _columns(conn, table: str) -> set[str]:
    rows = conn.execute(text(f"PRAGMA table_info({table})")).fetchall()
    return {r[1] for r in rows}


def _add_column_if_missing(conn, table: str, column_def: str, column_name: str, notes: list[str]) -> bool:
    cols = _columns(conn, table)
    if column_name in cols:
        return False
    conn.execute(text(f"ALTER TABLE {table} ADD COLUMN {column_def}"))
    notes.append(f"added column {table}.{column_name}")
    return True


def _ensure_schema_migrations_table(conn) -> None:
    conn.execute(
        text(
            """
            CREATE TABLE IF NOT EXISTS schema_migrations (
                version INTEGER PRIMARY KEY,
                name TEXT NOT NULL,
                applied_at TEXT NOT NULL
            )
            """
        )
    )


def _get_version(conn) -> int:
    if not _table_exists(conn, "schema_migrations"):
        # Legacy DB without migration table: if core tables exist, consider baseline v1.
        if _table_exists(conn, "devices") and _table_exists(conn, "measurements"):
            return 1
        return 0
    row = conn.execute(text("SELECT MAX(version) FROM schema_migrations")).fetchone()
    value = row[0] if row else None
    if value is None:
        if _table_exists(conn, "devices") and _table_exists(conn, "measurements"):
            return 1
        return 0
    return int(value)


def _set_version(conn, version: int, name: str) -> None:
    conn.execute(
        text(
            "INSERT OR IGNORE INTO schema_migrations(version, name, applied_at) VALUES (:v, :n, :t)"
        ),
        {"v": version, "n": name, "t": _utcnow_iso()},
    )
    conn.execute(text(f"PRAGMA user_version = {int(version)}"))


def _migration_1_baseline(conn, notes: list[str]) -> None:
    """Baseline marker for existing DBs created before explicit migrations."""
    notes.append("baseline schema marked as version 1")


def _migration_2_tranche1(conn, notes: list[str]) -> None:
    """Tranche 1: additive columns for device formats/mappings and alert evolution."""
    if _table_exists(conn, "devices"):
        _add_column_if_missing(conn, "devices", "message_format TEXT NOT NULL DEFAULT 'json'", "message_format", notes)
        _add_column_if_missing(conn, "devices", "mapping_spec JSON", "mapping_spec", notes)
        conn.execute(text("UPDATE devices SET message_format = 'json' WHERE message_format IS NULL OR trim(message_format) = ''"))

    if _table_exists(conn, "measurements"):
        _add_column_if_missing(conn, "measurements", "metadata_json JSON", "metadata_json", notes)

    if _table_exists(conn, "alert_rules"):
        _add_column_if_missing(conn, "alert_rules", "conditions_json JSON", "conditions_json", notes)
        _add_column_if_missing(conn, "alert_rules", "condition_mode TEXT NOT NULL DEFAULT 'all'", "condition_mode", notes)
        _add_column_if_missing(conn, "alert_rules", "max_age_seconds INTEGER", "max_age_seconds", notes)
        _add_column_if_missing(conn, "alert_rules", "reactivation_pending INTEGER NOT NULL DEFAULT 0", "reactivation_pending", notes)

        rows = conn.execute(
            text(
                """
                SELECT id, device_id, metric, operator, threshold
                FROM alert_rules
                WHERE conditions_json IS NULL
                """
            )
        ).fetchall()
        converted = 0
        for row in rows:
            rule_id, device_id, metric, operator, threshold = row
            if metric is None or operator is None or threshold is None or device_id is None:
                continue
            condition = {
                "device_id": device_id,
                "metric": metric,
                "operator": operator,
                "threshold": threshold,
            }
            conn.execute(
                text("UPDATE alert_rules SET conditions_json = :cj, condition_mode = COALESCE(condition_mode, 'all') WHERE id = :id"),
                {"cj": json.dumps([condition]), "id": rule_id},
            )
            converted += 1
        if converted:
            notes.append(f"converted {converted} legacy alert rules to single-condition conditions_json")
        conn.execute(text("UPDATE alert_rules SET condition_mode = 'all' WHERE condition_mode IS NULL OR trim(condition_mode) = ''"))

    if _table_exists(conn, "alerts"):
        _add_column_if_missing(conn, "alerts", "trigger_snapshot JSON", "trigger_snapshot", notes)
        _add_column_if_missing(conn, "alerts", "acknowledged_at DATETIME", "acknowledged_at", notes)
        _add_column_if_missing(conn, "alerts", "note TEXT", "note", notes)
        _add_column_if_missing(conn, "alerts", "resolved_reason TEXT", "resolved_reason", notes)


MIGRATIONS: dict[int, tuple[str, Any]] = {
    1: ("baseline", _migration_1_baseline),
    2: ("tranche1_additive_columns", _migration_2_tranche1),
}


def get_schema_status(engine: Engine) -> dict[str, Any]:
    with engine.connect() as conn:
        version = _get_version(conn)
        tables = {
            name: _table_exists(conn, name)
            for name in ["devices", "measurements", "alert_rules", "alerts", "schema_migrations"]
        }
        return {
            "current_version": version,
            "latest_version": LATEST_SCHEMA_VERSION,
            "tables": tables,
            "user_version": conn.execute(text("PRAGMA user_version")).scalar() or 0,
        }


def run_migrations(engine: Engine, dry_run: bool = False, backup_path: str | None = None) -> MigrationReport:
    report = MigrationReport(dry_run=dry_run, backup_path=backup_path)

    with engine.connect() as conn:
        trans = conn.begin()
        try:
            _ensure_schema_migrations_table(conn)
            current = _get_version(conn)
            report.current_version = current

            if current > LATEST_SCHEMA_VERSION:
                raise RuntimeError(
                    f"Database schema version {current} is newer than app supports ({LATEST_SCHEMA_VERSION})."
                )

            core_exists = _table_exists(conn, "devices") and _table_exists(conn, "measurements")
            if not core_exists:
                report.notes.append("core tables missing; skipping migrations (create_all will initialize fresh DB)")
                conn.execute(text(f"PRAGMA user_version = {int(current)}"))
                if dry_run:
                    trans.rollback()
                    report.notes.append("dry-run: transaction rolled back (no changes committed)")
                else:
                    trans.commit()
                return report

            # Legacy DB: tables exist but no migration rows -> record baseline marker.
            has_v1 = conn.execute(text("SELECT 1 FROM schema_migrations WHERE version = 1")).fetchone() is not None
            if current >= 1 and not has_v1:
                _set_version(conn, 1, MIGRATIONS[1][0])
                report.notes.append("recorded baseline migration row (v1)")

            for version in range(1, LATEST_SCHEMA_VERSION + 1):
                name, fn = MIGRATIONS[version]
                if version <= current:
                    report.skipped.append(version)
                    continue
                fn(conn, report.notes)
                _set_version(conn, version, name)
                report.applied.append(version)
                if dry_run:
                    report.notes.append(f"dry-run executed migration {version}: {name}")

            final_version = _get_version(conn)
            conn.execute(text(f"PRAGMA user_version = {int(final_version)}"))
            if dry_run:
                trans.rollback()
                report.notes.append("dry-run: transaction rolled back (no changes committed)")
            else:
                trans.commit()
                report.current_version = final_version
            return report
        except Exception:
            trans.rollback()
            raise


def run_migrations_safe(engine: Engine, dry_run: bool = False, backup_path: str | None = None) -> MigrationReport:
    """Run migrations; dry-run executes then rolls back."""
    return run_migrations(engine, dry_run=dry_run, backup_path=backup_path)
