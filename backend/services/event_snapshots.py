"""Persist the last successful response for each calendar source or VCI week."""
from contextlib import closing
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import sqlite3

MAX_AGE_SECONDS = 3600


def snapshot_path() -> Path:
    default = Path(__file__).resolve().parents[2] / "data/sqlite/event_snapshots.sqlite"
    return Path(os.environ.get("EVENT_SNAPSHOT_DB_PATH") or default).expanduser().resolve()


def read_snapshots(*keys: str) -> dict:
    path = snapshot_path()
    try:
        with closing(sqlite3.connect(f"{path.as_uri()}?mode=ro", uri=True, timeout=1)) as db:
            placeholders = ",".join("?" for _ in keys)
            rows = db.execute(
                f"SELECT key, updated_at, payload FROM snapshots WHERE key IN ({placeholders})", keys,
            )
            return {
                key: {
                    "updatedAt": updated_at,
                    "stale": (datetime.now(timezone.utc) - datetime.fromisoformat(updated_at)).total_seconds()
                    > MAX_AGE_SECONDS,
                    "events": json.loads(payload),
                }
                for key, updated_at, payload in rows
            }
    except sqlite3.OperationalError:
        if path.exists():
            raise
        return {}


def save_snapshot(key: str, events: list[dict], started_at: datetime) -> None:
    path = snapshot_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(path)) as db, db:
        db.execute(
            "CREATE TABLE IF NOT EXISTS snapshots "
            "(key TEXT PRIMARY KEY, updated_at TEXT NOT NULL, payload TEXT NOT NULL)"
        )
        db.execute(
            """INSERT INTO snapshots VALUES (?, ?, ?)
               ON CONFLICT(key) DO UPDATE SET updated_at=excluded.updated_at, payload=excluded.payload
               WHERE excluded.updated_at >= snapshots.updated_at""",
            (key, started_at.isoformat(), json.dumps(events, ensure_ascii=False)),
        )
