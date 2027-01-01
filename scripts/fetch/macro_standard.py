"""Build macro_series, one table of standard codes, from the source series in macro_prices.

Runs at the end of both macro jobs; rebuild by hand with
    .venv/bin/python scripts/fetch/macro_standard.py
"""
from __future__ import annotations

import argparse
from calendar import monthrange
from datetime import date
import logging
from pathlib import Path
import sqlite3
from statistics import median
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from backend.services.macro_series import SERIES, Series, provider  # noqa: E402

LOGGER = logging.getLogger(__name__)
MAX_DIFFERENCE = 0.03  # between two sources of one series, as a share of its usual size
# A balance is small next to the trade behind it, so rounding weighs more. Small sectors are revised more.
LOOSER = {'VN_TRADE_BALANCE': 0.1, **{f'VN_GDP_{sector}_VND': 0.05 for sector in ('FORESTRY', 'MINING', 'ARTS')}}
MIN_OVERLAP = 4
MAX_RATE = 60  # % a year; a source now and then drops the decimal point

Points = dict[str, float]


def period_end(day: str, frequency: str) -> str:
    """Last day of the month, quarter or year holding ``day``."""
    if frequency == 'D':
        return day
    year, month = int(day[:4]), int(day[5:7])
    month = {'M': month, 'Q': (month + 2) // 3 * 3, 'Y': 12}[frequency]
    return date(year, month, monthrange(year, month)[1]).isoformat()


def to_periods(rows: list[tuple[str, float]], frequency: str, factor: float) -> Points:
    """Last value of each period that is over. ``rows`` are in date order."""
    if frequency in 'MQ':
        # TradingView starts some monthly series with yearly figures, which are not comparable.
        while len(rows) > 1 and (date.fromisoformat(rows[1][0]) - date.fromisoformat(rows[0][0])).days > 300:
            rows = rows[1:]
    if frequency == 'Y':
        # A monthly or quarterly source gives a year only once the year is over.
        seen = {day[:4] for day, _ in rows}
        if len(rows) > 1.5 * len(seen):
            rows = [row for row in rows if row[0][5:7] == '12']
    today = date.today().isoformat()
    return {end: value if factor == 1 else float(f'{value * factor:.12g}')
            for day, value in rows if (end := period_end(day, frequency)) <= today}


def agree(main: Points, other: Points) -> float | None:
    """Median difference where both have a value, against the usual size; None when they barely overlap."""
    shared = main.keys() & other.keys()
    if len(shared) < MIN_OVERLAP:
        return None
    size = median(abs(main[day]) for day in shared)
    return median(abs(main[day] - other[day]) for day in shared) / size if size else None


def drop_spikes(points: Points) -> Points:
    """Without single days far from both neighbours, which exchange rates do not have."""
    days = sorted(points)
    return {day: points[day] for index, day in enumerate(days) if not (
        0 < index < len(days) - 1
        and abs(points[day] / points[days[index - 1]] - 1) > 0.08 and abs(points[day] / points[days[index + 1]] - 1) > 0.08
        and abs(points[days[index - 1]] / points[days[index + 1]] - 1) < 0.04
    )}


def merge(code: str, series: Series, read) -> dict[str, tuple[float, str]]:
    """{date: (value, provider)} from the main source, then from the others where it has a gap.

    Daily series take other sources only before the first and after the last date.
    """
    merged: dict[str, tuple[float, str]] = {}
    for symbol, factor in series.sources:
        points = to_periods(read(symbol), series.frequency, factor)
        if series.unit[0] == '%/năm':
            points = {day: value for day, value in points.items() if value <= MAX_RATE}
        if series.group.startswith('fx'):
            points = drop_spikes(points)
        if merged:
            difference = agree({day: value for day, (value, _) in merged.items()}, points)
            if difference is not None and difference > LOOSER.get(code, MAX_DIFFERENCE):
                LOGGER.warning('%s: %s differs by %.1f%%, left out', code, symbol, difference * 100)
                continue
        # Two daily quotes differ a little, so mixing them day by day would look like movement.
        first, last = (min(merged), max(merged)) if merged and series.frequency == 'D' else ('', '')
        added = {day: (value, provider(symbol)) for day, value in points.items()
                 if day not in merged and not first <= day <= last}
        if merged and added:
            LOGGER.info('%s: %d dates from %s', code, len(added), symbol)
        merged.update(added)
    return merged


def build(db: sqlite3.Connection) -> int:
    def read(symbol: str) -> list[tuple[str, float]]:
        return db.execute('SELECT date, close FROM macro_prices WHERE symbol = ? ORDER BY date', (symbol,)).fetchall()

    rows = []
    for code, series in SERIES.items():
        merged = merge(code, series, read)
        if not merged:
            LOGGER.warning('%s: no data', code)
        rows += [(code, day, value, source) for day, (value, source) in sorted(merged.items())]
    with db:  # readers keep the old table until this commits
        db.execute('CREATE TABLE IF NOT EXISTS macro_series (symbol TEXT NOT NULL, date TEXT NOT NULL, close REAL NOT NULL,'
                   ' source TEXT NOT NULL, PRIMARY KEY (symbol, date)) WITHOUT ROWID')
        db.execute('DELETE FROM macro_series')
        db.executemany('INSERT INTO macro_series VALUES (?, ?, ?, ?)', rows)
    LOGGER.info('macro_series: %d series, %d rows', len({row[0] for row in rows}), len(rows))
    return len(rows)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--db', type=Path, default=ROOT / 'data/sqlite/macro_history.sqlite')
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format='%(asctime)s %(levelname)s %(message)s')
    db = sqlite3.connect(args.db, timeout=30)
    try:
        build(db)
    finally:
        db.close()


if __name__ == '__main__':
    main()
