"""Refresh changed SQLite sources, committing each linked group as a single transaction."""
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


def refresh(conn, group):
    """Update every changed source of a group, {path: tables}, in one transaction."""
    timestamps = dict(conn.execute("SELECT dataset, copied_at_utc FROM inventory"))
    changed = {path: tables for path, tables in group.items()
               if not all(name in timestamps and
                          datetime.fromisoformat(timestamps[name]).timestamp() > modified(path)
                          for name, _, _ in tables)}
    if not changed:
        return
    attached = []
    try:
        for index, path in enumerate(changed):
            conn.execute(f"ATTACH DATABASE ? AS src{index}", (path.as_uri() + "?mode=ro",))
            attached.append(f"src{index}")
        with conn:
            started = datetime.now(timezone.utc).isoformat()
            conn.execute("BEGIN")
            built = {row[0] for row in conn.execute("SELECT name FROM main.sqlite_master WHERE type='table'")}
            for schema, (path, tables) in zip(attached, changed.items()):
                for name, table, fields in tables:
                    # A dataset registered after the last full build has no table yet.
                    count = copy_table(conn, name, table, fields, refresh=name in built, schema=schema)
                    if name == "statement_metrics":
                        enrich_labels(conn)
                    conn.execute("INSERT OR REPLACE INTO inventory VALUES (?,?,?,?)",
                                 (name, path.name, count, started))
            validate_snapshot(conn)
        print(started, ", ".join(path.name for path in changed), flush=True)
    finally:
        for schema in attached:
            conn.execute(f"DETACH {schema}")


def source_groups():
    """Group tables by file, keeping files that are validated against each other together."""
    files = defaultdict(list)
    for name, source, table, fields in sources():
        files[Path(source).resolve()].append((name, table, fields))
    # Screener exchanges must match the company directory. Refreshed one at a time,
    # a share changing exchange fails that check in either order.
    linked = {path: tables for path, tables in files.items()
              if {"companies", "screener"} & {name for name, _, _ in tables}}
    return [linked] * bool(linked) + [{path: tables} for path, tables in files.items() if path not in linked]


def main():
    if not OUTPUT.exists():
        build()
    failed = []
    with closing(sqlite3.connect(OUTPUT.as_uri(), uri=True, timeout=30)) as conn:
        if conn.execute("PRAGMA user_version").fetchone()[0] != 2:
            raise RuntimeError("Rebuild with python -m scripts.build_standard_data")
        for group in source_groups():
            try:
                refresh(conn, group)
            except (sqlite3.Error, OSError, ValueError):
                names = [path.name for path in group]
                logging.exception("Could not refresh %s", ", ".join(names))
                failed.extend(names)
    book = OUTPUT.with_name("data_dictionary.xlsx")
    if not book.exists() or book.stat().st_mtime < OUTPUT.stat().st_mtime:
        export_dictionary()
    if failed:
        raise RuntimeError(f"Failed sources: {failed}")


if __name__ == "__main__":
    main()
