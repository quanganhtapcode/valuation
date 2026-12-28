"""Period-matched comparables. No target-company quote enters the peer adjustment."""

import calendar
import logging
import math
import sqlite3
from contextlib import closing
from datetime import date
from statistics import median

from backend.db import db_file

logger = logging.getLogger(__name__)
MIN_MATCHES = 5


def implied_book(row: dict) -> float | None:
    """Extract book per share from ratios computed at the same reference price."""
    eps, pe, pb = (float(row.get(field) or 0) for field in ('eps', 'pe', 'pb'))
    if eps > 0 and pe > 0 and pb > 0 and math.isfinite(eps * pe / pb):
        return eps * pe / pb
    return None


def next_twelve_months(years: list[dict], today: date) -> dict | None:
    forecasts = {int(row['year']): row for row in years if row['is_forecast'] and row.get('eps')}
    current, following = forecasts.get(today.year), forecasts.get(today.year + 1)
    elapsed = today.timetuple().tm_yday / (366 if calendar.isleap(today.year) else 365)
    if not current or not following:
        if current:
            return {**current, 'remaining_weight': 1 - elapsed}
        return following

    def blend(field):
        a, b = current.get(field), following.get(field)
        return b if a is None else a if b is None else (1 - elapsed) * a + elapsed * b

    fields = ('eps', 'roe', 'profit_growth', 'revenue_growth', 'dividend_yield')
    book0, book1 = implied_book(current), implied_book(following)
    return {
        **{field: blend(field) for field in fields},
        'bvps': (1 - elapsed) * book0 + elapsed * book1 if book0 and book1 else None,
        'blend': {str(today.year): round(1 - elapsed, 6), str(today.year + 1): round(elapsed, 6)},
        'year': following['year'], 'is_forecast': True,
        'fetched_at': following.get('fetched_at'),
    }


def matched_peers(rows: list[tuple], today: date) -> dict:
    """Rebase size-adjusted trailing medians using paired forward/trailing ratios.

    Comparing the same firms in both periods avoids a large-cap coverage premium.
    The paired ratios cancel the common quote. Keep only full-year pairs.
    """
    by_symbol = {symbol: (pe, pb) for symbol, pe, pb, _ in rows}
    if len(by_symbol) < MIN_MATCHES:
        return {}
    try:
        with closing(sqlite3.connect(f"file:{db_file('valuation_cache')}?mode=ro", uri=True)) as conn:
            conn.row_factory = sqlite3.Row
            forecasts = {}
            for row in conn.execute(
                """SELECT ticker, year, is_forecast, eps, pe, pb, fetched_at
                   FROM vci_financial_data_years WHERE is_forecast = 1 AND eps > 0
                   AND year IN (?, ?)""", (today.year, today.year + 1),
            ):
                symbol = row['ticker'].upper()
                if symbol in by_symbol:
                    forecasts.setdefault(symbol, []).append(dict(row))
    except sqlite3.Error as exc:
        logger.debug("Forward peer data unavailable: %s", exc)
        return {}
    pairs = {'pe': {}, 'pb': {}}
    for symbol, records in forecasts.items():
        selected = next_twelve_months(records, today)
        if not selected or not selected.get('blend'):
            continue
        prices = [row['pe'] * row['eps'] for row in records if (row['pe'] or 0) > 0]
        if len(prices) != 2 or max(prices) > 1.02 * min(prices):
            continue
        quote = median(prices)
        for field, amount, trailing, limit in zip(
            ('pe', 'pb'), (selected['eps'], selected['bvps']), by_symbol[symbol], (80, 20),
        ):
            if amount and 0 < trailing <= limit and 0 < quote / amount <= limit:
                pairs[field][symbol] = quote / amount / trailing
    return {
        key: {'count': len(values), 'symbols': sorted(values),
              'factor': median(values.values()) if len(values) >= MIN_MATCHES else None}
        for key, values in pairs.items()
    }


def ratio_history(symbol: str, today: date) -> dict:
    """Last 20 completed quarters, excluding annual rows and nonpositive ratios."""
    last = today.year * 4 + (today.month - 1) // 3
    try:
        with closing(sqlite3.connect(f"file:{db_file('stats_financial')}?mode=ro", uri=True)) as conn:
            rows = conn.execute(
                """SELECT year_report, quarter_report, pe, pb, ev_to_ebitda
                   FROM stats_financial_history WHERE ticker = ?
                   AND quarter_report BETWEEN 1 AND 4
                   AND year_report * 4 + quarter_report BETWEEN ? AND ?
                   ORDER BY year_report, quarter_report""",
                (symbol, last - 19, last),
            ).fetchall()
    except sqlite3.Error:
        return {}
    if not rows:
        return {}
    result = {'start': f'{rows[0][0]} Q{rows[0][1]}', 'end': f'{rows[-1][0]} Q{rows[-1][1]}'}
    for index, key in enumerate(('pe', 'pb', 'ev_to_ebitda'), 2):
        values = [r[index] for r in rows if r[index] and r[index] > 0 and math.isfinite(r[index])]
        result[key] = {'count': len(values), 'median': median(values) if values else None}
    return result
