"""
Batch-fetch VCI IQ news + events for all symbols → data/sqlite/vci_news_events.sqlite

Run:
    python -m backend.updater.batch_news            # full refresh
    python -m backend.updater.batch_news --incremental  # only symbols not fetched today
"""
from __future__ import annotations

import argparse
import json
import logging
import os
import sqlite3
import sys
import time
import random
import threading
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
from datetime import date, datetime, timedelta, timezone
from contextlib import ExitStack, closing

from backend.sqlite_utils import read_connection
from pathlib import Path

import requests

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger(__name__)

# ── Config ────────────────────────────────────────────────────────────────────

VCI_IQ_BASE = "https://iq.vietcap.com.vn/api/iq-insight-service/v1"
VCI_HEADERS = {
    "accept": "application/json",
    "accept-language": "en-US,en;q=0.9",
    "origin": "https://trading.vietcap.com.vn",
    "referer": "https://trading.vietcap.com.vn/",
    "user-agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
    ),
}

TABS: dict[str, dict] = {
    "news":     {"path": "news",   "extra": {"languageId": "1"}},
    "dividend": {"path": "events", "extra": {"eventCode": "DIV,ISS"}},
    "insider":  {"path": "events", "extra": {"eventCode": "DDIND,DDINS,DDRP"}},
    "agm":      {"path": "events", "extra": {"eventCode": "AGME,AGMR,EGME"}},
    "other":    {"path": "events", "extra": {"eventCode": "AIS,MA,MOVE,NLIS,OTHE,RETU,SUSP"}},
}

MAX_WORKERS = 4   # concurrent HTTP requests
PAGE_SIZE   = 50   # items per request
_thread_http = threading.local()

# ── DB path ───────────────────────────────────────────────────────────────────

def _db_path() -> str:
    env = os.environ.get("VCI_NEWS_EVENTS_DB_PATH")
    if env:
        return env
    candidates = [
        Path(__file__).parent.parent.parent / "data" / "sqlite" / "vci_news_events.sqlite",
        Path("/var/www/valuation/data/sqlite/vci_news_events.sqlite"),
    ]
    for c in candidates:
        if c.parent.exists():
            return str(c)
    return str(candidates[0])


def _create_items_table(conn: sqlite3.Connection, table: str) -> None:
    # Table names are internal constants, never supplied by a request.
    conn.execute(f"""
        CREATE TABLE {table} (
            id          TEXT NOT NULL,
            symbol      TEXT NOT NULL,
            tab         TEXT NOT NULL,
            public_date TEXT,
            title       TEXT,
            raw_json    TEXT NOT NULL,
            fetched_at  TEXT NOT NULL,
            PRIMARY KEY (id, symbol, tab)
        )
    """)


def _ensure_items_schema(conn: sqlite3.Connection) -> None:
    columns = conn.execute("PRAGMA table_info(items)").fetchall()
    if not columns:
        _create_items_table(conn, "items")
        return
    expected = (
        ("id", "TEXT", 1, None), ("symbol", "TEXT", 1, None),
        ("tab", "TEXT", 1, None), ("public_date", "TEXT", 0, None),
        ("title", "TEXT", 0, None), ("raw_json", "TEXT", 1, None),
        ("fetched_at", "TEXT", 1, None),
    )
    primary = tuple(row[1] for row in sorted(columns, key=lambda row: row[5]) if row[5])
    if (tuple((row[1], row[2].upper(), row[3], row[4]) for row in columns) != expected
            or primary not in {("id", "tab"), ("id", "symbol", "tab")}):
        raise RuntimeError("Unsupported news/events items schema; migration was not applied")
    if primary == ("id", "symbol", "tab"):
        return

    # Rebuild only the known legacy schema. Unknown dependencies need an explicit
    # migration so they cannot be silently dropped or changed by a table rebuild.
    extra_objects = conn.execute("""SELECT name FROM sqlite_master
        WHERE tbl_name='items' AND (type='trigger' OR
            (type='index' AND name NOT IN ('sqlite_autoindex_items_1', 'idx_items_symbol_tab')))
        UNION ALL SELECT name FROM sqlite_master WHERE type='view'""").fetchall()
    if extra_objects or conn.execute("PRAGMA foreign_key_list(items)").fetchall():
        raise RuntimeError("Unsupported news/events items dependencies; migration was not applied")
    for (table,) in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall():
        quoted = table.replace('"', '""')
        if any(row[2] == "items" for row in conn.execute(f'PRAGMA foreign_key_list("{quoted}")')):
            raise RuntimeError("Foreign key references news/events items; migration was not applied")
    index = conn.execute("PRAGMA index_info(idx_items_symbol_tab)").fetchall()
    if index and [row[2] for row in index] != ["symbol", "tab", "public_date"]:
        raise RuntimeError("Unsupported news/events items index; migration was not applied")

    before = conn.execute("SELECT COUNT(*) FROM items").fetchone()[0]
    _create_items_table(conn, "items_symbol_key_migration")
    conn.execute("""INSERT INTO items_symbol_key_migration
        (id, symbol, tab, public_date, title, raw_json, fetched_at)
        SELECT id, symbol, tab, public_date, title, raw_json, fetched_at FROM items""")
    if conn.execute("SELECT COUNT(*) FROM items_symbol_key_migration").fetchone()[0] != before:
        raise RuntimeError("News/events items migration changed the row count")
    conn.execute("DROP TABLE items")
    conn.execute("ALTER TABLE items_symbol_key_migration RENAME TO items")


def _init_db(conn: sqlite3.Connection) -> None:
    if conn.in_transaction:
        raise RuntimeError("News/events schema initialization requires no active transaction")
    conn.execute("PRAGMA busy_timeout=5000")
    mode = conn.execute("PRAGMA journal_mode=WAL").fetchone()[0]
    if mode.lower() != "wal":
        raise RuntimeError("News/events database requires WAL mode")
    with conn:
        conn.execute("BEGIN IMMEDIATE")
        _ensure_items_schema(conn)
        conn.execute("""CREATE INDEX IF NOT EXISTS idx_items_symbol_tab
            ON items(symbol, tab, public_date DESC)""")

        conn.execute("""CREATE TABLE IF NOT EXISTS fetch_meta (
            symbol       TEXT NOT NULL,
            tab          TEXT NOT NULL,
            last_fetched TEXT,
            item_count   INTEGER DEFAULT 0,
            PRIMARY KEY (symbol, tab)
        )""")


# ── Fetch ─────────────────────────────────────────────────────────────────────

def _fetch_tab(symbol: str, tab: str) -> list[dict]:
    cfg = TABS[tab]
    today = date.today()
    params = {
        "ticker": symbol,
        "fromDate": "20100101",
        "toDate":   f"{today.year + 1}{today.month:02d}{today.day:02d}",
        "page": "0",
        "size": str(PAGE_SIZE),
        **cfg["extra"],
    }
    # Each pool worker owns its session; reuse TCP/TLS connections without
    # sharing mutable session state across threads.
    http = getattr(_thread_http, 'session', requests)
    resp = http.get(
        f"{VCI_IQ_BASE}/{cfg['path']}",
        params=params,
        headers=VCI_HEADERS,
        timeout=(5, 20),
    )
    resp.raise_for_status()
    payload = resp.json()
    if not isinstance(payload, dict) or payload.get("successful") is False or payload.get("status") not in (None, 200, "200"):
        raise ValueError("Unsuccessful news/events response")
    data = payload.get("data")
    items = data.get("content") if isinstance(data, dict) else None
    if not isinstance(items, list) or any(not isinstance(item, dict) for item in items):
        raise ValueError("Invalid news/events response; preserving the previous snapshot")
    return items


def _row_from_item(item: dict, symbol: str, tab: str, now: str) -> tuple:
    item_id = item.get("id") or item.get("newsId") or ""
    if not item_id:
        return None
    pub = (
        item.get("publicDate")
        or item.get("displayDate1")
        or item.get("displayDate2")
        or ""
    )
    if pub:
        pub = pub[:10]  # keep only date part
    title = (
        item.get("newsTitle")
        or item.get("eventTitleEn")
        or item.get("eventTitleVi")
        or item.get("eventNameEn")
        or ""
    )
    return (str(item_id), symbol, tab, pub, title,
            json.dumps(item, ensure_ascii=False, sort_keys=True, separators=(",", ":")), now)


# ── Worker ────────────────────────────────────────────────────────────────────

class RequestPacer:
    """One start interval for the whole pool, including retries."""

    def __init__(self, interval: float, deadline: float):
        self.minimum = self.interval = interval
        self.deadline = deadline
        self.next_start = 0.0
        self.lock = threading.Lock()

    def wait(self):
        while True:
            with self.lock:
                now = time.monotonic()
                if max(now, self.next_start) >= self.deadline:
                    return False
                delay = self.next_start - now
                if delay <= 0:
                    self.next_start = now + self.interval
                    return True
            time.sleep(delay)

    def slow_down(self, retry_after: str = ""):
        with self.lock:
            self.interval = min(60, max(2, self.interval * 2))
            pause = int(retry_after) if retry_after.isdigit() else 0
            self.next_start = max(self.next_start, time.monotonic() + max(pause, self.interval))

    def success(self):
        with self.lock:
            self.interval = max(self.minimum, self.interval * 0.95)


def pending_batch(symbols, recent, cursor, limit):
    # Rotate the full queue first. A successful cursor is absent from the pending subset.
    queue = [(sym, tab) for sym in symbols for tab in TABS]
    if cursor in queue:
        offset = queue.index(cursor) + 1
        queue = queue[offset:] + queue[:offset]
    pending = [task for task in queue if task not in recent]
    return pending[:limit or None], max(0, len(pending) - limit) if limit else 0


def _work(symbol: str, tab: str, retries: int, pacer: RequestPacer) -> tuple[str, str, int, str | None, list[dict]]:
    """Retry transient failures without holding a database transaction."""
    for attempt in range(retries + 1):
        if not pacer.wait():
            return (symbol, tab, 0, "time_budget", [])
        try:
            items = _fetch_tab(symbol, tab)
            pacer.success()
            return (symbol, tab, len(items), None, items)
        except Exception as exc:
            if isinstance(exc, requests.HTTPError) and exc.response is not None:
                if exc.response.status_code not in (429, 500, 502, 503, 504):
                    return (symbol, tab, 0, str(exc), [])
            response = getattr(exc, "response", None)
            pacer.slow_down(response.headers.get("Retry-After", "") if response is not None else "")
            if attempt == retries:
                return (symbol, tab, 0, str(exc), [])
            time.sleep(2 ** attempt + random.uniform(0, 0.4))
    raise AssertionError('Unreachable retry loop')


def _store_result(conn: sqlite3.Connection, symbol: str, tab: str, items: list[dict]) -> None:
    """Serialize before starting a short transaction; preserve prior data on failure."""
    now = datetime.now(timezone.utc).isoformat()
    rows = [row for item in items if (row := _row_from_item(item, symbol, tab, now))]
    if len(rows) != len(items):
        raise ValueError("News/events items lack IDs; preserving previous freshness")
    rows = list({row[0]: row for row in rows}.values())
    with conn:
        if rows:
            conn.executemany("""INSERT INTO items
                (id, symbol, tab, public_date, title, raw_json, fetched_at)
                VALUES (?,?,?,?,?,?,?)
                ON CONFLICT(id, symbol, tab) DO UPDATE SET
                    public_date=excluded.public_date, title=excluded.title,
                    raw_json=excluded.raw_json, fetched_at=excluded.fetched_at
                WHERE items.public_date IS NOT excluded.public_date
                   OR items.title IS NOT excluded.title
                   OR items.raw_json IS NOT excluded.raw_json""", rows)
        conn.execute(
            "INSERT OR REPLACE INTO fetch_meta VALUES (?,?,?,?)",
            (symbol, tab, now, len(rows)),
        )


# ── Main ──────────────────────────────────────────────────────────────────────

def run(incremental: bool = False, *, symbols: list[str] | None = None, workers: int = MAX_WORKERS, retries: int = 2,
        max_runtime: float = 1800, max_consecutive_errors: int = 20,
        interval: float = 1.0, batch_size: int = 0, refresh_hours: int = 0) -> int:
    if not 0 <= interval <= 60 or batch_size < 0 or refresh_hours < 0 or (refresh_hours and not incremental):
        raise ValueError("Invalid pacing, batch size or incremental refresh interval")
    if max_runtime <= 0 or max_consecutive_errors < 1 or not 1 <= workers <= 20 or not 0 <= retries <= 5:
        raise ValueError("Runtime and consecutive-error limits must be positive")
    deadline = time.monotonic() + max_runtime
    pacer = RequestPacer(interval, deadline)
    db_path = _db_path()
    logger.info("DB: %s", db_path)

    # Load symbols from vci_screening
    screen_db = str(Path(db_path).parent / "vci_screening.sqlite")
    if not Path(screen_db).exists():
        logger.error("vci_screening.sqlite not found at %s", screen_db)
        sys.exit(1)

    with read_connection(screen_db) as screen_conn:
        universe = [row[0] for row in screen_conn.execute("SELECT DISTINCT ticker FROM screening_data WHERE ticker IS NOT NULL AND ticker != ''").fetchall()]
    scope = 'subset' if symbols is not None else ('batch' if batch_size else 'full')
    symbols = sorted(set(symbols if symbols is not None else universe))
    if not symbols:
        logger.error("No symbols to fetch")
        return 1
    logger.info("Symbols: %d", len(symbols))

    with closing(sqlite3.connect(db_path, timeout=5)) as conn:
        _init_db(conn)
        conn.execute("CREATE TABLE IF NOT EXISTS meta(k TEXT PRIMARY KEY, v TEXT)")
        conn.executemany("INSERT OR REPLACE INTO meta VALUES (?,?)", [
            ('last_run_started', datetime.now(timezone.utc).isoformat()),
            ('last_run_status', 'running'), ('last_run_scope', scope)])
        conn.commit()

        already_fetched: set[tuple[str, str]] = set()
        if incremental:
            now = datetime.now(timezone.utc)
            cutoff = (now - timedelta(hours=refresh_hours)).isoformat() if refresh_hours else now.date().isoformat()
            rows = conn.execute(
                "SELECT symbol, tab FROM fetch_meta WHERE last_fetched >= ?", (cutoff,)
            ).fetchall()
            already_fetched = {(row[0], row[1]) for row in rows}
            logger.info("Skipping %d already-fetched (symbol, tab) pairs", len(already_fetched))

        previous = None
        if incremental and symbols and scope != 'subset':
            cursor = conn.execute("SELECT v FROM meta WHERE k='resume_cursor'").fetchone()
            if cursor:
                try:
                    previous = tuple(json.loads(cursor[0]))
                except (TypeError, ValueError):
                    pass
        tasks, deferred = pending_batch(symbols, already_fetched, previous, batch_size)
        logger.info("Deferred to following batches: %d", deferred)
        last_attempted = None
        logger.info("Tasks to run: %d", len(tasks))

        done = 0
        errors = 0
        consecutive_errors = 0
        stop_reason = ''

        session_lock = threading.Lock()
        with ExitStack() as sessions:
            def init_http_worker():
                with session_lock:
                    _thread_http.session = sessions.enter_context(requests.Session())

            with ThreadPoolExecutor(max_workers=workers, initializer=init_http_worker) as pool:
                # Keep at most one request per worker in flight. A failed upstream
                # must not leave thousands of queued requests behind the breaker.
                task_iter = iter(tasks)
                futures = set()
                def fill_workers():
                    while len(futures) < workers:
                        task = next(task_iter, None)
                        if task is None:
                            break
                        futures.add(pool.submit(_work, *task, retries, pacer))

                fill_workers()
                while futures:
                    if time.monotonic() >= deadline:
                        stop_reason = 'time_budget'
                        for pending in futures:
                            pending.cancel()
                        break
                    completed, _ = wait(futures, timeout=1, return_when=FIRST_COMPLETED)
                    if not completed:
                        continue
                    future = next(iter(completed))
                    futures.remove(future)
                    symbol, tab, count, err, items = future.result()
                    if err == "time_budget":
                        stop_reason = "time_budget"
                        break
                    last_attempted = (symbol, tab)
                    errors_before = errors
                    done += 1

                    if err:
                        errors += 1
                        if done % 100 == 0 or errors <= 5:
                            logger.warning("ERR %s/%s: %s", symbol, tab, err)
                        # Keep last successful freshness metadata on upstream errors.
                    else:
                        try:
                            _store_result(conn, symbol, tab, items)
                        except (sqlite3.Error, ValueError) as exc:
                            errors += 1
                            logger.error("Store failed %s/%s: %s", symbol, tab, exc)

                    consecutive_errors = consecutive_errors + 1 if errors > errors_before else 0
                    if consecutive_errors >= max_consecutive_errors:
                        stop_reason = 'consecutive_errors'
                        for pending in futures:
                            pending.cancel()
                        break
                    if done % 25 == 0 and scope != 'subset':
                        with conn:
                            conn.execute("INSERT OR REPLACE INTO meta VALUES ('resume_cursor', ?)",
                                         (json.dumps(last_attempted),))
                    if done % 100 == 0:
                        logger.info("Progress: %d/%d (errors: %d)", done, len(tasks), errors)
                    # Drain completed work before scheduling replacements so that
                    # the failure streak can stop further network calls promptly.
                    if not any(f.done() for f in futures):
                        fill_workers()

        if last_attempted is not None and scope != 'subset':
            conn.execute("INSERT OR REPLACE INTO meta VALUES ('resume_cursor', ?)",
                         (json.dumps(last_attempted),))
        conn.executemany("INSERT OR REPLACE INTO meta VALUES (?,?)", [
            ('last_run_finished', datetime.now(timezone.utc).isoformat()),
            ('last_run_status', 'partial' if errors or stop_reason else 'ok'),
            ('last_run_reason', stop_reason),
            ('last_run_unprocessed', str(len(tasks) - done)),
            ('last_run_total', str(len(tasks))), ('last_run_deferred', str(deferred)),
            ('last_run_success', str(done - errors)),
            ('last_run_failed', str(errors))])
        conn.commit()

    logger.info("Done. Tasks: %d/%d, errors: %d, stop_reason: %s", done, len(tasks), errors, stop_reason or "complete")

    # Report DB size
    with read_connection(db_path) as conn:
        total = conn.execute("SELECT COUNT(*) FROM items").fetchone()[0]
        symbols_done = conn.execute("SELECT COUNT(DISTINCT symbol) FROM items").fetchone()[0]
        logger.info("DB: %d items across %d symbols", total, symbols_done)

    return 75 if errors or stop_reason else 0


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--incremental", action="store_true", help="Skip symbols fetched today")
    parser.add_argument("--symbols", help="Comma-separated tickers; default is the full universe")
    parser.add_argument("--workers", type=int, default=MAX_WORKERS)
    parser.add_argument("--retries", type=int, default=2)
    parser.add_argument("--max-runtime", type=float, default=1800, help="Stop after this many seconds of ingestion (default: 1800)")
    parser.add_argument("--max-consecutive-errors", type=int, default=20, help="Stop after this many consecutive failed tasks")
    parser.add_argument("--interval", type=float, default=1.0, help="Minimum seconds between request starts")
    parser.add_argument("--batch-size", type=int, default=0, help="Maximum pairs per run (0 for all)")
    parser.add_argument("--refresh-hours", type=int, default=0, help="Rolling incremental window (0 for UTC day)")
    args = parser.parse_args()
    if args.max_runtime <= 0 or args.max_consecutive_errors < 1:
        parser.error("runtime and consecutive-error limits must be positive")
    if not 1 <= args.workers <= 20 or not 0 <= args.retries <= 5:
        parser.error("workers must be 1..20 and retries must be 0..5")
    symbols = [symbol.strip().upper() for symbol in args.symbols.split(',') if symbol.strip()] if args.symbols is not None else None
    return run(incremental=args.incremental, symbols=symbols, workers=args.workers, retries=args.retries,
               max_runtime=args.max_runtime, max_consecutive_errors=args.max_consecutive_errors,
               interval=args.interval, batch_size=args.batch_size, refresh_hours=args.refresh_hours)


if __name__ == "__main__":
    raise SystemExit(main())
