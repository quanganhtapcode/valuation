"""Refresh changed SQLite sources, committing each source as a single transaction."""
from collections import defaultdict
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
import sqlite3
import logging

from scripts.build_standard_data import OUTPUT, build, copy_table, enrich_labels, sources, validate_snapshot
from scripts.export_data_dictionary import main as export_dictionary


def modified(path: Path) -> float:
    stamp = path.stat().st_mtime
    try:
        return max(stamp, Path(str(path) + "-wal").stat().st_mtime)
    except FileNotFoundError:
        return stamp


def refresh(conn, path, tables):
    timestamps = dict(conn.execute("SELECT dataset, copied_at_utc FROM inventory"))
    if all(name in timestamps and datetime.fromisoformat(timestamps[name]).timestamp() > modified(path)
           for name, _, _ in tables):
        return
    conn.execute("ATTACH DATABASE ? AS src", (path.as_uri() + "?mode=ro",))
    try:
        with conn:
            started = datetime.now(timezone.utc).isoformat()
            conn.execute("BEGIN")
            built = {row[0] for row in conn.execute("SELECT name FROM main.sqlite_master WHERE type='table'")}
            for name, table, fields in tables:
                # A dataset registered after the last full build has no table yet.
                count = copy_table(conn, name, table, fields, refresh=name in built)
                if name == "statement_metrics":
                    enrich_labels(conn)
                conn.execute("INSERT OR REPLACE INTO inventory VALUES (?,?,?,?)",
                             (name, path.name, count, started))
            validate_snapshot(conn)
        print(started, path.name, flush=True)
    finally:
        conn.execute("DETACH src")


def main():
    groups = defaultdict(list)
    for name, source, table, fields in sources():
        groups[Path(source).resolve()].append((name, table, fields))
    if not OUTPUT.exists():
        build()
    failed = []
    with closing(sqlite3.connect(OUTPUT.as_uri(), uri=True, timeout=30)) as conn:
        if conn.execute("PRAGMA user_version").fetchone()[0] != 2:
            raise RuntimeError("Rebuild with python -m scripts.build_standard_data")
        for path, tables in groups.items():
            try:
                refresh(conn, path, tables)
            except (sqlite3.Error, OSError, ValueError):
                logging.exception("Could not refresh %s", path.name)
                failed.append(path.name)
    book = OUTPUT.with_name("data_dictionary.xlsx")
    if not book.exists() or book.stat().st_mtime < OUTPUT.stat().st_mtime:
        export_dictionary()
    if failed:
        raise RuntimeError(f"Failed sources: {failed}")


if __name__ == "__main__":
    main()
