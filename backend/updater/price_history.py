"""
Price History Updater
Fetches historical price data from VCI API and stores in vci_price_history.sqlite.
Stored separately from vietnam_stocks.db so it can be deleted/rebuilt independently.
"""

import argparse
import os
import sqlite3
import logging
import time
import random
import math
import threading
from datetime import datetime, timezone
from contextlib import closing
from backend.db import read_connection
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import List, Dict

from backend.data_sources.vci import VCIClient
from backend.db import db_file
from backend.security_master import etf_symbols

os.makedirs('logs', exist_ok=True)
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[logging.StreamHandler()]
)
logger = logging.getLogger(__name__)

PRICE_HISTORY_SCHEMA = """
CREATE TABLE IF NOT EXISTS stock_price_history (
    symbol  TEXT NOT NULL,
    time    TEXT NOT NULL,
    open    REAL,
    high    REAL,
    low     REAL,
    close   REAL,
    volume  INTEGER,
    PRIMARY KEY (symbol, time)
);
CREATE TABLE IF NOT EXISTS meta (k TEXT PRIMARY KEY, v TEXT);
CREATE INDEX IF NOT EXISTS idx_ph_time   ON stock_price_history(time);
"""


def _ensure_schema(db_path: str) -> None:
    conn = sqlite3.connect(db_path)
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA synchronous=NORMAL;")
    for stmt in PRICE_HISTORY_SCHEMA.strip().split(';'):
        stmt = stmt.strip()
        if stmt:
            conn.execute(stmt)
    conn.commit()
    conn.close()


class PriceHistoryUpdater:
    database = "prices"
    include_etfs = True
    """Fetches and updates historical price data for all stocks and ETFs."""

    def __init__(
        self,
        max_workers: int = 3,
        delay: float = 0.3,
        pages_per_symbol: int = 5,
        incremental: bool = True,
        recent_page_size: int = 250,
        retries: int = 2,
        retry_backoff: float = 1.5,
    ):
        if max_workers < 1 or delay < 0 or pages_per_symbol < 1 or retries < 0:
            raise ValueError("Workers/pages must be positive; delay/retries non-negative")
        self._request_lock = threading.Lock()
        self._next_request_at = 0.0
        self.price_db_path = db_file(self.database)
        self.screening_db_path = db_file("screening")
        self.max_workers = max_workers
        self.delay = delay
        self.pages_per_symbol = pages_per_symbol
        self.incremental = incremental
        self.recent_page_size = recent_page_size
        self.retries = retries
        self.retry_backoff = retry_backoff

        _ensure_schema(self.price_db_path)
        logger.info(f"Price history DB: {self.price_db_path}")

        self.stats = {
            'total': 0,
            'success': 0,
            'failed': 0,
            'records_inserted': 0,
            'up_to_date': 0,
            'retried_ok': 0,
        }

    def _wait_turn(self) -> None:
        # Reserve request starts globally, including retries and new symbols.
        # Release the lock before network I/O so workers can overlap latency.
        with self._request_lock:
            remaining = self._next_request_at - time.monotonic()
            if remaining > 0:
                time.sleep(remaining)
            self._next_request_at = time.monotonic() + self.delay

    def _fetch_recent_with_retry(self, symbol: str, page: int = 0) -> list[dict] | None:
        """
        Fetch one history page with retry/backoff for transient 403/5xx or network issues.
        """
        max_attempts = self.retries + 1
        for attempt in range(1, max_attempts + 1):
            self._wait_turn()
            result = VCIClient.fetch_price_history_page(
                symbol=symbol,
                page=page,
                size=self.recent_page_size,
            )
            if result is not None:
                if attempt > 1:
                    with self._request_lock:
                        self.stats['retried_ok'] += 1
                return result
            if attempt < max_attempts:
                sleep_sec = (self.retry_backoff ** (attempt - 1)) + random.uniform(0, 0.4)
                time.sleep(sleep_sec)
        return None

    def get_latest_date(self, symbol: str) -> str | None:
        """Return the latest committed trading date for a symbol."""
        with read_connection(self.price_db_path) as conn:
            latest = conn.execute(
                "SELECT MAX(time) FROM stock_price_history WHERE symbol = ?", (symbol,)
            ).fetchone()[0]
            return str(latest) if latest else None

    def get_all_symbols(self) -> List[str]:
        """Read the stock and ETF universe without creating a missing database."""
        with read_connection(self.screening_db_path) as conn:
            symbols = [row[0] for row in conn.execute(
                "SELECT DISTINCT ticker FROM screening_data ORDER BY ticker") if row[0]]
        if self.include_etfs:
            symbols += etf_symbols()
        logger.info("Found %d symbols to update", len(symbols))
        return symbols

    def insert_price_records(self, symbol: str, records: List[Dict], *, replace: bool = False) -> int:
        """Upsert OHLCV records, or swap the whole symbol with ``replace``. Returns inserted count."""
        if not records:
            return 0

        unknown_ok = replace or not self.incremental
        rows = []
        for record in records:
            if not isinstance(record, dict):
                raise ValueError('Price record must be an object')
            trading_date = str(record.get('tradingDate') or record.get('time') or record.get('date') or '')[:10]
            datetime.strptime(trading_date, '%Y-%m-%d')

            def first_value(*keys, default=None):
                return next((record[k] for k in keys if record.get(k) is not None), default)

            values = [first_value('openPrice', 'open'), first_value('highestPrice', 'high'),
                      first_value('lowestPrice', 'low'), first_value('closePrice', 'matchPrice', 'close')]
            if unknown_ok:
                # A few old sessions have 0 for a price the source does not know.
                values = [None if v is None or float(v) == 0 else v for v in values]
            if not all(math.isfinite(float(v)) and float(v) > 0 for v in values if v is not None or not unknown_ok):
                raise ValueError('OHLC values must be finite and positive')
            volume = float(first_value('totalVolume', 'totalMatchVolume', 'volume', default=0))
            if not math.isfinite(volume) or volume < 0 or not volume.is_integer():
                raise ValueError('Volume must be a non-negative integer')
            rows.append((symbol, trading_date, *values, int(volume)))

        # Validate the entire symbol before opening a write transaction. This
        # prevents a bad later candle from committing an incomplete backfill.
        with closing(sqlite3.connect(self.price_db_path, timeout=30)) as conn:
            with conn:
                if replace:
                    conn.execute("DELETE FROM stock_price_history WHERE symbol = ?", (symbol,))
                conn.executemany(
                    """
                    INSERT INTO stock_price_history (symbol, time, open, high, low, close, volume)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(symbol, time) DO UPDATE SET
                        open=coalesce(excluded.open, open), high=coalesce(excluded.high, high),
                        low=coalesce(excluded.low, low), close=coalesce(excluded.close, close),
                        volume=excluded.volume
                    WHERE stock_price_history.open IS NOT excluded.open
                       OR stock_price_history.high IS NOT excluded.high
                       OR stock_price_history.low IS NOT excluded.low
                       OR stock_price_history.close IS NOT excluded.close
                       OR stock_price_history.volume IS NOT excluded.volume
                    """, rows,
                )
        return len(rows)

    def fetch_and_store_symbol(self, symbol: str) -> Dict:
        try:
            latest_date = self.get_latest_date(symbol) if self.incremental else None
            records = []
            for page in range(self.pages_per_symbol):
                batch = self._fetch_recent_with_retry(symbol, page)
                if batch is None:
                    raise ValueError(f'Price-history page {page} failed')
                dates = []
                for record in batch:
                    date_text = str(record.get('tradingDate') or record.get('time') or record.get('date') or '')[:10]
                    datetime.strptime(date_text, '%Y-%m-%d')
                    dates.append(date_text)
                records.extend(row for row, day in zip(batch, dates) if not latest_date or day >= latest_date)
                if latest_date and any(day <= latest_date for day in dates):
                    break
                if len(batch) < self.recent_page_size:
                    break
                if latest_date and page + 1 == self.pages_per_symbol:
                    raise ValueError('Incremental gap exceeds page limit; rerun with --pages increased')

            if not records:
                if latest_date and batch:
                    return {'symbol': symbol, 'success': True, 'inserted': 0, 'up_to_date': True}
                raise ValueError('No price history returned; cannot confirm freshness')
            inserted = self.insert_price_records(symbol, records)
            if inserted != len(records):
                raise ValueError(f'Only {inserted}/{len(records)} valid price records stored')
            logger.info('+ %s: %d records upserted', symbol, inserted)
            return {'symbol': symbol, 'success': True, 'inserted': inserted}
        except Exception as exc:
            logger.error('x %s: %s', symbol, exc)
            return {'symbol': symbol, 'success': False, 'error': str(exc), 'inserted': 0}

    def _record_run(self, values: dict) -> None:
        with closing(sqlite3.connect(self.price_db_path)) as conn:
            with conn:
                conn.executemany('INSERT OR REPLACE INTO meta(k,v) VALUES (?,?)',
                                 [(key, str(value)) for key, value in values.items()])

    def run(self, symbols: List[str] = None, test_mode: bool = False):
        start_time = time.time()
        logger.info("=" * 70)
        logger.info(
            f"Price History Update — {self.pages_per_symbol} pages x {self.recent_page_size} = "
            f"~{self.pages_per_symbol * self.recent_page_size} candles per symbol"
        )
        logger.info("=" * 70)

        scope = 'subset' if symbols is not None or test_mode else 'full'
        if symbols is None:
            symbols = self.get_all_symbols()
        symbols = list(dict.fromkeys(symbols))
        if test_mode:
            symbols = symbols[:5]
            logger.info(f"TEST MODE: {len(symbols)} symbols only")

        self.stats = dict.fromkeys(self.stats, 0)
        self.stats['total'] = len(symbols)
        self._record_run({'last_run_started': datetime.now(timezone.utc).isoformat(),
                          'last_run_status': 'running', 'last_run_scope': scope, 'last_run_total': len(symbols)})
        if not symbols:
            logger.error("No symbols to process")
            self._record_run({'last_run_status': 'failed', 'last_run_failed': 0})
            return dict(self.stats)

        logger.info(f"Processing {len(symbols)} symbols with {self.max_workers} workers…")
        failed_symbols = []

        with ThreadPoolExecutor(max_workers=self.max_workers) as executor:
            future_to_symbol = {
                executor.submit(self.fetch_and_store_symbol, sym): sym
                for sym in symbols
            }
            for future in as_completed(future_to_symbol):
                result = future.result()
                if result['success']:
                    self.stats['success'] += 1
                    self.stats['records_inserted'] += result.get('inserted', 0)
                    if result.get('up_to_date'):
                        self.stats['up_to_date'] += 1
                else:
                    self.stats['failed'] += 1
                    failed_symbols.append(result['symbol'])

        elapsed = time.time() - start_time
        logger.info("=" * 70)
        logger.info(f"Done — {self.stats['success']}/{self.stats['total']} ok, "
                    f"{self.stats['records_inserted']} records upserted, {elapsed:.1f}s")
        if self.incremental:
            logger.info(f"Up-to-date symbols: {self.stats['up_to_date']}")
            logger.info(f"Recovered by retry: {self.stats['retried_ok']}")
        if failed_symbols:
            logger.warning(f"Failed ({len(failed_symbols)}): {', '.join(failed_symbols[:30])}")
            if len(failed_symbols) > 30:
                logger.warning(f"  … and {len(failed_symbols) - 30} more")
        self._record_run({
            'last_run_finished': datetime.now(timezone.utc).isoformat(),
            'last_run_status': 'partial' if failed_symbols else 'ok',
            'last_run_success': self.stats['success'], 'last_run_failed': self.stats['failed'],
            'last_run_records': self.stats['records_inserted'],
            'last_run_up_to_date': self.stats['up_to_date'],
        })
        return dict(self.stats)


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Update canonical VCI stock price history"
    )
    parser.add_argument(
        "--test",
        "-t",
        action="store_true",
        help="Update only the first five symbols",
    )
    parser.add_argument(
        "--symbols",
        help="Comma-separated symbols to update, for example VCB,FPT,VNM",
    )
    parser.add_argument(
        "--full",
        action="store_true",
        help="Fetch full history instead of the latest incremental page",
    )
    parser.add_argument(
        "--pages",
        type=int,
        default=None,
        help="Pages per symbol (default: 1 incremental, 10 full)",
    )
    parser.add_argument("--workers", type=int, default=3, help="Concurrent fetch workers (default: 3)")
    parser.add_argument("--delay", type=float, default=0.3, help="Minimum seconds between request starts across all workers (default: 0.3)")
    args = parser.parse_args()
    if not 1 <= args.workers <= 20 or args.delay < 0:
        parser.error("workers must be 1..20 and delay must be non-negative")
    if args.pages is not None and args.pages < 1:
        parser.error("--pages must be at least 1")
    return args


def main() -> int:
    os.makedirs('logs', exist_ok=True)
    args = _parse_args()
    symbols = [symbol.strip().upper() for symbol in args.symbols.split(',') if symbol.strip()] if args.symbols else None
    incremental = not args.full
    pages_per_symbol = args.pages if args.pages is not None else (1 if incremental else 10)

    updater = PriceHistoryUpdater(
        max_workers=args.workers,
        delay=args.delay,
        pages_per_symbol=pages_per_symbol,
        incremental=incremental,
        # 1,000 is the source's largest page; ten reach back to the first session in 2000.
        recent_page_size=250 if incremental else 1000,
        retries=2,
        retry_backoff=1.5,
    )
    stats = updater.run(symbols=symbols, test_mode=args.test)
    return 1 if not stats['total'] else (75 if stats['failed'] else 0)


if __name__ == '__main__':
    raise SystemExit(main())
