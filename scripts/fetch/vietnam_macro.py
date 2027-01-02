#!/usr/bin/env python3
"""Refresh Vietnam and world economic observations without deleting history."""
from __future__ import annotations

import argparse
from bisect import bisect_right
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import date, datetime, timedelta, timezone
import json
import logging
import math
from pathlib import Path
import re
import secrets
import sqlite3
import statistics
import sys
import time

import websocket

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from backend.services.macro_names import CROSS_CURRENCIES  # noqa: E402
import macro_bulk  # noqa: E402
import macro_sources  # noqa: E402
import macro_standard  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_DB = ROOT / 'data/sqlite/macro_history.sqlite'
SYMBOLS = tuple('ECONOMICS:' + code for code in (
    'VNINBR', 'VNIRYY', 'VNGDPYY', 'VNGDPCP', 'VNGDPS', 'VNGDPMAN',
    'VNGDPA', 'VNGDPPC', 'VNGNP', 'VNGFCF', 'VNCPI', 'VNFI', 'VNCIR',
    'VNGASP', 'VNINTR', 'VNFER', 'VNM2', 'VNDIR', 'VNEXP', 'VNIMP',
    'VNBOT', 'VNFDI', 'VNUR', 'VNWAG', 'VNMW', 'VNPOP', 'VNIPYY', 'VNRSYY',
    'VNGDG', 'VNCA', 'VNCAG', 'VNM0', 'VNM1', 'VNTA', 'VNED', 'VNPPI', 'VNTOT', 'VNGSP',
    'USINTR', 'USIRYY', 'USCIR', 'USUR', 'USNFP', 'USGDPQQ',
    'USGDPYY', 'USPPIYY', 'USRSYY', 'USIPYY', 'USBCOI', 'USCCI', 'USIJC', 'USM2',
    'CNGDPYY', 'CNIRYY', 'CNINTR', 'CNBOT', 'CNEXPYY', 'CNIPYY', 'CNRSYY', 'CNFER', 'EUUR', 'JPUR',
    *(country + code for country in ('EU', 'GB', 'JP', 'KR', 'TW', 'TH', 'ID', 'MY', 'PH', 'SG', 'IN', 'AU')
      for code in ('INTR', 'IRYY', 'GDPYY')),
))
DAILY_SYMBOLS = ('TVC:VN05Y', 'TVC:VN10Y', 'FX_IDC:USDVND')
ALL_SYMBOLS = (*SYMBOLS, *DAILY_SYMBOLS, *macro_sources.SYMBOLS)
SLOW_DAYS = 4  # between two looks at a page of monthly or quarterly details
LOGGER = logging.getLogger(__name__)


def decode_messages(buffer: str) -> tuple[list[str], str]:
    messages = []
    while buffer:
        match = re.match(r'~m~(\d+)~m~', buffer)
        if match is None:
            if '~m~'.startswith(buffer) or re.match(r'^~m~\d*(?:~m?)?$', buffer):
                break
            raise ValueError('Invalid TradingView frame')
        end = match.end() + int(match.group(1))
        if len(buffer) < end:
            break
        messages.append(buffer[match.end():end])
        buffer = buffer[end:]
    return messages, buffer


def normalize_bars(bars: list[dict], opens_evening_before: bool = False) -> list[tuple[str, float]]:
    today = datetime.now(timezone.utc).date().isoformat()
    rows = {}
    for bar in bars:
        values = bar.get('v', [])
        if len(values) < 5:
            continue
        timestamp, close = float(values[0]), float(values[4])
        if not math.isfinite(timestamp) or not math.isfinite(close):
            continue
        # Trading days of currencies and bonds open at 17:00 in New York, on the calendar day before.
        opened = datetime.fromtimestamp(timestamp, timezone.utc) + timedelta(hours=12 if opens_evening_before else 0)
        date = opened.date().isoformat()
        if date <= today:
            rows[date] = close
    if not rows:
        raise ValueError('Empty economic series')
    return sorted(rows.items())


def fetch_series(symbol: str, timeout: float = 30) -> list[tuple[str, float]]:
    session = 'cs_' + secrets.token_hex(6)
    socket = websocket.create_connection(
        'wss://data.tradingview.com/socket.io/websocket',
        origin='https://www.tradingview.com', timeout=timeout,
    )
    def send(method: str, params: list) -> None:
        body = json.dumps({'m': method, 'p': params}, separators=(',', ':'))
        socket.send(f'~m~{len(body)}~m~{body}')
    try:
        send('set_auth_token', ['unauthorized_user_token'])
        send('chart_create_session', [session, ''])
        definition = '=' + json.dumps({'symbol': symbol, 'adjustment': 'splits', 'session': 'regular'}, separators=(',', ':'))
        send('resolve_symbol', [session, 'sym1', definition])
        # Monthly resolution preserves the original observation dates for monthly,
        # quarterly and annual economics; 12M would shift annual observations.
        send('create_series', [session, 's1', 's1', 'sym1',
                               '1D' if symbol in ('ECONOMICS:VNINBR', *DAILY_SYMBOLS) else '1M',
                               6000 if symbol in DAILY_SYMBOLS else 600])
        deadline = time.monotonic() + timeout
        buffer = ''
        bars = []
        while time.monotonic() < deadline:
            socket.settimeout(max(0.1, deadline - time.monotonic()))
            received = socket.recv()
            if not received:
                raise RuntimeError('TradingView disconnected before completing series')
            buffer += received.decode() if isinstance(received, bytes) else received
            messages, buffer = decode_messages(buffer)
            for body in messages:
                if body.startswith('~h~'):
                    socket.send(f'~m~{len(body)}~m~{body}')
                    continue
                message = json.loads(body)
                method, params = message.get('m'), message.get('p', [])
                if method in ('series_error', 'symbol_error', 'critical_error', 'protocol_error'):
                    raise RuntimeError(f'TradingView {method}: {params}')
                if method == 'timescale_update' and len(params) > 1:
                    bars.extend(params[1].get('s1', {}).get('s', []))
                if method == 'series_completed':
                    return normalize_bars(bars, symbol in DAILY_SYMBOLS)
        raise TimeoutError('TradingView series did not complete')
    finally:
        socket.close()


class OldSource(ValueError):
    """The answer lacks the newest saved value; nothing to save, and asking again would not help."""


def same_path(existing: dict[str, float], rows: list[tuple[str, float]]) -> bool:
    """Whether rows on other days follow the saved values. AriStock draws every few days of a long
    series and moves those days from one visit to the next, so two visits may share no date."""
    days = sorted(existing)
    pairs = [(existing[days[bisect_right(days, day) - 1]], value) for day, value in rows if days[0] <= day <= days[-1]]
    if len(pairs) < macro_standard.MIN_OVERLAP:
        return False
    size = statistics.median(max(abs(old), abs(new)) for old, new in pairs)
    return statistics.median(abs(old - new) for old, new in pairs) <= macro_standard.MAX_DIFFERENCE * size


def save_series(db: sqlite3.Connection, symbol: str, rows: list[tuple[str, float]], check_unit: bool = True) -> int:
    if not rows or len(dict(rows)) != len(rows) or any(not math.isfinite(value) for _, value in rows):
        raise ValueError('Invalid or duplicate economic observations')
    existing = dict(db.execute('SELECT date, close FROM macro_raw WHERE symbol=?', (symbol,)))
    ratios = [abs(value / existing[date]) for date, value in rows if date in existing and existing[date] and value]
    if existing and not any(date in existing for date, _ in rows) and not same_path(existing, rows):
        raise ValueError('No overlapping dates; refusing to join incompatible histories')
    if check_unit and ratios and not 0.1 <= statistics.median(ratios) <= 10:
        raise ValueError('Possible unit change; refusing to mix incompatible values')
    if existing and rows[-1][0] < max(existing):
        raise OldSource('Source is older than the saved observations')
    with db:
        db.executemany('INSERT OR REPLACE INTO macro_raw (symbol,date,close) VALUES (?,?,?)', [(symbol, date, close) for date, close in rows])
        macro_standard.fetched_now(db, symbol, rows[-1][0], len(rows))
    return sum(date not in existing for date, _ in rows)


def fetch_one(symbol: str, timeout: float, retries: int) -> list[tuple[str, float]]:
    for attempt in range(retries):
        try:
            if symbol in macro_sources.SYMBOLS:
                return macro_sources.fetch(symbol, timeout)
            return fetch_series(symbol, timeout)
        except Exception as exc:
            LOGGER.warning('%s attempt=%d: %s', symbol, attempt + 1, exc)
            if attempt + 1 == retries:
                raise
            time.sleep(2 * (attempt + 1))


def refresh_crosses(db: sqlite3.Connection) -> None:
    """VND per unit of other currencies, from one USD/VND series and their rates against the dollar."""
    with db:
        db.execute("DELETE FROM macro_raw WHERE symbol LIKE 'CROSS:%'")
        for code in CROSS_CURRENCIES:
            quote, rate = f'USD{code}=X', 'vnd.close / quote.close'
            if code == 'EUR':
                quote, rate = 'EURUSD=X', 'vnd.close * quote.close'
            elif f'ECB:USD{code}' in macro_bulk.ECB:
                quote = f'ECB:USD{code}'
            db.execute(f'''INSERT INTO macro_raw (symbol, date, close)
                           SELECT ?, vnd.date, round({rate}, 6)
                           FROM macro_raw AS vnd JOIN macro_raw AS quote ON quote.date = vnd.date
                           WHERE vnd.symbol = 'FX_IDC:USDVND' AND quote.symbol = ? AND quote.close > 0''',
                       (f'CROSS:{code}VND', quote))


def refresh_calculated(db: sqlite3.Connection) -> None:
    """Series their source stopped giving, worked out from others in the same way."""
    with db:
        db.execute("DELETE FROM macro_raw WHERE symbol LIKE 'CALC:%'")
        # Banks may trade up to 5% above the central rate since 17 October 2022 (3% before). Change here if the band does.
        db.execute("""INSERT INTO macro_raw (symbol, date, close)
                      SELECT 'CALC:USDVND_CEILING', date, round(close * 1.05, 2) FROM macro_raw
                      WHERE symbol = 'ALGO:VN_FX_RATE_TY_GIA_SBV_TRUNG_TAM' AND date >= '2022-10-17'""")
        db.execute("""INSERT INTO macro_raw (symbol, date, close)
                      SELECT 'CALC:VN_DEPOSIT_GROWTH_YTD', month.date, round((month.close / december.close - 1) * 100, 4)
                      FROM macro_raw AS month JOIN macro_raw AS december ON december.symbol = month.symbol
                       AND december.date = (substr(month.date, 1, 4) - 1) || '-12-31'
                      WHERE month.symbol = 'ARISTOCK:VN-DEPOSITS' AND december.close > 0""")
        # In December, prices since last December are prices over the year. Only inside the monthly history.
        db.execute("""INSERT INTO macro_raw (symbol, date, close)
                      SELECT 'CALC:VN_CPI_YTD', date(date, 'start of month', '+1 month', '-1 day'), close FROM macro_raw
                      WHERE symbol = 'ECONOMICS:VNIRYY' AND substr(date, 6, 2) = '12'
                       AND date > (SELECT min(date) FROM macro_raw WHERE symbol = 'ARISTOCK:VN-CPI-YTD')""")


def saved_range(db: sqlite3.Connection, symbols: tuple[str, ...]) -> tuple[date, date] | None:
    marks = ','.join('?' * len(symbols))
    first, last = db.execute(f'SELECT min(date), max(date) FROM macro_raw WHERE symbol IN ({marks})', symbols).fetchone()
    return (date.fromisoformat(first), date.fromisoformat(last)) if first else None


def refresh_bulk(db: sqlite3.Connection, name: str) -> bool:
    """Save every series of one macro_bulk source; False when any of it failed."""
    symbols, fetch, wait_days = macro_bulk.SOURCES[name]
    marks = ','.join('?' * len(symbols))
    oldest, known = db.execute(
        f'SELECT min(fetched_at), count(*) FROM macro_fetch_status WHERE symbol IN ({marks})', symbols).fetchone()
    if wait_days and known == len(symbols) and datetime.now(timezone.utc) - datetime.fromisoformat(oldest) < timedelta(days=wait_days):
        LOGGER.info('%s is recent, skipped', name)
        return True
    try:
        # Series new to the list need their whole history.
        series = fetch(None if name == 'nso' and known < len(symbols) else saved_range(db, symbols))
    except Exception as exc:
        LOGGER.warning('%s not updated: %s', name, exc)
        return False
    ok = True
    if not series:
        LOGGER.warning('%s not updated: no data', name)
        return False
    for symbol, rows in series.items():
        try:
            # A revised growth rate near zero can change tenfold; nso reads its units from the tables.
            save_series(db, symbol, rows, check_unit=name != 'nso')
        except OldSource:
            pass
        except ValueError as exc:
            LOGGER.warning('%s not updated: %s', symbol, exc)
            ok = False
    LOGGER.info('%s series=%d points=%d', name, len(series), sum(map(len, series.values())))
    return ok


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--db', type=Path, default=DEFAULT_DB)
    parser.add_argument('--symbols', nargs='+', choices=ALL_SYMBOLS, help='default: every series, and the macro_bulk sources')
    parser.add_argument('--timeout', type=float, default=30)
    parser.add_argument('--retries', type=int, default=3)
    parser.add_argument('--workers', type=int, default=3)
    parser.add_argument('--dry-run', action='store_true')
    args = parser.parse_args()
    bulk = () if args.symbols or args.dry_run else tuple(macro_bulk.SOURCES)
    fresh = () if args.symbols else ALL_SYMBOLS
    logging.basicConfig(level=logging.INFO, format='%(asctime)s %(levelname)s %(message)s')
    db = sqlite3.connect(args.db, timeout=30) if not args.dry_run else None
    if db:
        macro_standard.prepare(db)
    if fresh:
        # A retry after a partial run asks only for what is still missing.
        hour_ago = (datetime.now(timezone.utc) - timedelta(hours=1)).isoformat()
        days_ago = (datetime.now(timezone.utc) - timedelta(days=SLOW_DAYS)).isoformat()
        done = {symbol for symbol, fetched in db.execute('SELECT symbol, fetched_at FROM macro_fetch_status')
                if fetched > (days_ago if symbol in macro_sources.SLOW else hour_ago)} if db else set()
        args.symbols = [symbol for symbol in fresh if symbol not in done]
    failed = []
    try:
        with ThreadPoolExecutor(max_workers=max(1, args.workers)) as pool:
            jobs = {pool.submit(fetch_one, symbol, args.timeout, max(1, args.retries)): symbol for symbol in args.symbols}
            for job in as_completed(jobs):
                symbol = jobs[job]
                try:
                    rows = job.result()
                    added = save_series(db, symbol, rows) if db else 0
                    LOGGER.info('%s points=%d latest=%s new=%d dry_run=%s', symbol, len(rows), rows[-1][0], added, args.dry_run)
                except OldSource as exc:
                    LOGGER.info('%s kept as it is: %s', symbol, exc)
                except Exception as exc:
                    LOGGER.warning('%s not updated: %s', symbol, exc)
                    failed.append(symbol)
        failed += [name for name in bulk if not refresh_bulk(db, name)]
        if bulk:
            refresh_crosses(db)
            refresh_calculated(db)
            macro_standard.build(db)
    finally:
        if db:
            db.close()
    LOGGER.info('Finished: success=%d failed=%d %s', len(args.symbols) + len(bulk) - len(failed), len(failed), ','.join(failed))
    return (75 if len(failed) < len(args.symbols) + len(bulk) else 1) if failed else 0


if __name__ == '__main__':
    raise SystemExit(main())
