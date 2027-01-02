#!/usr/bin/env python3
"""Store Vietcap's daily technical indicators, one latest snapshot per active stock.

Runs after the close on trading days:
    python scripts/fetch/vci_technical.py --db data/sqlite/vci_technical.sqlite

Exit 75 means a partial run: what was fetched is kept and ``safe_run.sh`` tries again,
which asks only for the stocks still missing.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import logging
import sqlite3
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

if not __package__:
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from backend.db import db_file
from backend.security_master import active_stock_symbols
from scripts.fetch import vci_financials_api as api

log = logging.getLogger(__name__)

FRAME = "ONE_DAY"
RESUME_WITHIN = dt.timedelta(hours=2)  # a retry of the same run, not the next day's run
PARTIAL = 75


def ensure_schema(conn: sqlite3.Connection) -> None:
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS technical_snapshots (
            ticker TEXT NOT NULL,
            timeframe TEXT NOT NULL,
            server_date_time TEXT,
            trace_id TEXT,
            api_status INTEGER,
            api_code INTEGER,
            api_msg TEXT,
            successful INTEGER,
            raw_json TEXT NOT NULL,
            fetched_at_utc TEXT NOT NULL,
            PRIMARY KEY (ticker, timeframe)
        );
        CREATE INDEX IF NOT EXISTS idx_technical_snapshots_timeframe ON technical_snapshots (timeframe, ticker);
        CREATE TABLE IF NOT EXISTS technical_meta (key TEXT PRIMARY KEY, value TEXT);
        CREATE TABLE IF NOT EXISTS meta (k TEXT PRIMARY KEY, v TEXT NOT NULL);
    """)


def fetch(session, symbol: str) -> dict[str, Any] | None:
    """The response for one stock; None when Vietcap has no indicators for it."""
    body = api.request_json(session, f"{api.V1_COMPANY_BASE}/{symbol}/technical/{FRAME}")
    data = body.get("data")
    if not data or not data.get("movingAverages"):
        return None
    if data.get("timeFrame") != FRAME:
        raise ValueError(f"Unexpected timeframe {data.get('timeFrame')!r}")
    return body


def store(conn: sqlite3.Connection, symbol: str, body: dict[str, Any], fetched_at: str) -> None:
    conn.execute("""
        INSERT OR REPLACE INTO technical_snapshots
            (ticker, timeframe, server_date_time, trace_id, api_status, api_code, api_msg, successful, raw_json, fetched_at_utc)
        VALUES (?, ?, ?, ?, ?, ?, ?, 1, ?, ?)
    """, (symbol, FRAME, body.get("serverDateTime"), body.get("traceId"), body.get("status"), body.get("code"),
          body.get("msg"), json.dumps(body, ensure_ascii=False), fetched_at))


def run(db: str, symbols: list[str], workers: int, *, resume: bool = True) -> int:
    started = dt.datetime.now(dt.timezone.utc).replace(microsecond=0)
    conn = sqlite3.connect(db, timeout=30)
    try:
        ensure_schema(conn)
        done = {row[0] for row in conn.execute(
            "SELECT ticker FROM technical_snapshots WHERE timeframe = ? AND fetched_at_utc >= ?",
            (FRAME, (started - RESUME_WITHIN).isoformat()))} if resume else set()
        wanted = [symbol for symbol in symbols if symbol not in done]
        log.info("Fetching %d stocks, %d already current", len(wanted), len(symbols) - len(wanted))
        saved = empty = failed = 0

        with api.build_opener() as session, ThreadPoolExecutor(workers) as pool:
            def work(symbol: str):
                try:
                    return symbol, fetch(session, symbol), None
                except Exception as error:  # one stock must not end the run
                    return symbol, None, error

            for symbol, body, error in pool.map(work, wanted):
                if error:
                    failed += 1
                    log.warning("%s: %s", symbol, error)
                elif body is None:
                    empty += 1
                else:
                    store(conn, symbol, body, started.isoformat())
                    saved += 1
                    if saved % 100 == 0:
                        conn.commit()

        finished = dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat()
        status = "ok" if not failed else "partial" if saved or done else "failed"
        conn.executemany("INSERT OR REPLACE INTO meta VALUES (?, ?)", [
            ("last_run_started", started.isoformat()), ("last_run_finished", finished), ("last_run_status", status),
            ("last_run_total", str(len(symbols))), ("last_run_success", str(saved)), ("last_run_failed", str(failed))])
        conn.executemany("INSERT OR REPLACE INTO technical_meta VALUES (?, ?)", [
            ("last_fetch_utc", started.isoformat()), ("last_fetch_count", str(saved))])
        conn.commit()
    finally:
        conn.close()
    log.info("Done: %d saved, %d without indicators, %d failed", saved, empty, failed)
    return {"ok": 0, "partial": PARTIAL, "failed": 1}[status]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--db", default=db_file("technical"))
    parser.add_argument("--symbols", default="", help="Comma-separated; default: every active stock")
    parser.add_argument("--workers", type=int, default=2)
    parser.add_argument("--delay", type=float, default=0.3, help="Seconds between request starts, over all workers")
    parser.add_argument("--retries", type=int, default=2)
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s", datefmt="%H:%M:%S")
    api.REQUEST_DELAY_S, api.REQUEST_RETRIES = max(0.0, args.delay), args.retries
    named = [symbol.strip().upper() for symbol in args.symbols.split(",") if symbol.strip()]
    symbols = named or active_stock_symbols()
    if not symbols:
        log.error("No active stocks found")
        return 1
    return run(args.db, symbols, max(1, args.workers), resume=not named)


if __name__ == "__main__":
    raise SystemExit(main())
