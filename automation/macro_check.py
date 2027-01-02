#!/usr/bin/env python3
"""Send one Telegram message when macro series fall behind, sources stop answering, or either recovers."""
from __future__ import annotations

import argparse
from contextlib import closing
from datetime import date, datetime, timedelta, timezone
import json
from pathlib import Path
import sqlite3
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from backend.services.macro_aristock import EVENTS  # noqa: E402
from backend.services.macro_series import ENDED, SERIES  # noqa: E402

DB = ROOT / 'data/sqlite/macro_history.sqlite'
MARKET_DB = ROOT / 'data/standard/market.sqlite'
STATE = ROOT / 'runtime/macro_check.json'
# Days from the last observation until the next one is late. Daily series stop for over a week at Tet.
LIMITS = {'D': 14, 'M': 75, 'Q': 130, 'Y': 600}
WORLD_BANK_LIMIT = 1900  # surveys come out years apart
# Published later than others of their frequency.
SLOW = {
    **dict.fromkeys(('FX_USD_NEER_D', 'VN_PADDY_D', 'VN_SHRIMP_D', 'VN_PANGASIUS_D'), 45),
    **dict.fromkeys(('VN_CREDIT_M', 'VN_CREDIT_VS_DEC_M', 'VN_DEPOSITS_M', 'VN_DEPOSITS_VS_DEC_M', 'VN_DEPOSITS_BUSINESS_M', 'VN_DEPOSITS_HOUSEHOLD_M',
                     'VN_M2_M', 'VN_M2_VS_DEC_M', 'VN_RESERVES_FX_M', 'VN_RESERVES_M', 'VN_RESERVES_GOLD_M', 'VN_RESERVES_MONTHS_M'), 200),
    # Only in the statistics office's workbook of trade by partner, which comes out late.
    **dict.fromkeys(('VN_EXPORT_HK_M', 'VN_IMPORT_HK_M', 'VN_EXPORT_IN_M', 'VN_IMPORT_IN_M'), 130),
    **{code: 230 for code, series in SERIES.items() if code.startswith('VN_BOP_') and series.frequency == 'Q'},
    **dict.fromkeys(('VN_PADDY_LONG_D', 'VN_RICE_MILLED_D', 'VN_PANGASIUS_FRY_D', 'VN_SHRIMP_TIGER_D', 'VN_SQUID_D', 'WORLD_STEEL_WIRE_CN_D',
                     'WORLD_MILK_POWDER_WHOLE_D', 'WORLD_MILK_POWDER_SKIM_D', 'VN_EXPORT_HALF_MONTH_D', 'VN_IMPORT_HALF_MONTH_D'), 45),
    'VN_HOG_FARM_NORTH_D': 90,
    **dict.fromkeys(('VN_BUDGET_REVENUE_YTD_M', 'VN_BUDGET_REVENUE_PLAN_SHARE_M', 'VN_BUDGET_SPENDING_YTD_M'), 150),
    **dict.fromkeys(('VN_IIP_USD_M', 'VN_CPI_2010_INDEX_M', 'VN_DEPOSITS_HOUSEHOLD_VS_DEC_M', 'FX_USDVND_AVG_M'), 230),
    # Tables the ministries publish every few months.
    **{code: 230 for code, series in SERIES.items() if series.group in ('fdi-year', 'fdi-total')},
    **{code: 300 for code, series in SERIES.items() if series.group == 'debt-quarter'},
}
SOURCE_DAYS = 14  # the slowest source is asked every 7 days
JOB_HOURS = 30
SYNC_HOURS = 3
MAX_LINES = 30


def limit(code: str) -> int:
    series = SERIES[code]
    if code in SLOW:
        return SLOW[code]
    if series.frequency == 'Y' and series.sources[0][0].startswith('WB:') and all(symbol.startswith(('WB:', 'ARISTOCK:')) for symbol, _ in series.sources):
        return WORLD_BANK_LIMIT
    return LIMITS[series.frequency]


def problems(db: sqlite3.Connection, now: datetime) -> dict[str, str]:
    """{key: description} of everything wrong now."""
    found = {}
    catalog = {code: (name, last) for code, name, last in db.execute('SELECT symbol, name_vi, last_date FROM macro_catalog')}
    today = now.astimezone().date()
    for code in SERIES:
        if code in ENDED or code in catalog and EVENTS.fullmatch(code):
            continue
        if code not in catalog:
            found[code] = f'{code}: không có dữ liệu'
            continue
        name, last = catalog[code]
        if (today - date.fromisoformat(last)).days > limit(code):
            found[code] = f'{name} ({code}): kỳ cuối {date.fromisoformat(last):%d/%m/%Y}'
    used = {symbol for code, series in SERIES.items() if code not in ENDED for symbol, _ in series.sources}
    fetched = {symbol: datetime.fromisoformat(stamp)
               for symbol, stamp in db.execute('SELECT symbol, fetched_at FROM macro_fetch_status')}
    for symbol in sorted(used & fetched.keys()):
        if now - fetched[symbol] > timedelta(days=SOURCE_DAYS):
            found[f'source {symbol}'] = f'Nguồn {symbol}: không nhận được số mới từ {fetched[symbol].astimezone():%d/%m/%Y}'
    # Yahoo symbols, without a colon, come from the job of 01:30.
    fetched = {symbol: stamp for symbol, stamp in fetched.items() if ':' in symbol}
    if not fetched or now - max(fetched.values()) > timedelta(hours=JOB_HOURS):
        found['job'] = 'Job vĩ mô 08:00 không lưu được gì trong hơn một ngày'
    return found


def sync_problem(source: Path, market: Path, now: datetime) -> dict[str, str]:
    """The copy in market.sqlite is refreshed every half hour; it is late when older than a settled source."""
    try:
        with closing(sqlite3.connect(f'{market.resolve().as_uri()}?mode=ro', uri=True, timeout=30)) as db:
            row = db.execute("SELECT copied_at_utc FROM inventory WHERE dataset = 'macro_series'").fetchone()
    except sqlite3.Error as exc:
        return {'sync': f'Không đọc được market.sqlite: {exc}'}
    changed = datetime.fromtimestamp(source.stat().st_mtime, timezone.utc)
    if row and (datetime.fromisoformat(row[0]) >= changed or now - changed < timedelta(hours=SYNC_HOURS)):
        return {}
    return {'sync': 'Bảng vĩ mô trong market.sqlite chưa được đồng bộ (xem logs/cron_standard.log)'}


def message(found: dict[str, str], known: dict[str, str]) -> str:
    """What changed since the last message; empty when nothing did."""
    parts = []
    for title, lines in (
        ('⚠️ Dữ liệu vĩ mô có vấn đề mới', [text for key, text in found.items() if key not in known]),
        ('✅ Đã trở lại bình thường', [text for key, text in known.items() if key not in found]),
    ):
        if lines:
            more = [f'… và {len(lines) - MAX_LINES} mục khác'] if len(lines) > MAX_LINES else []
            parts.append('\n'.join([f'{title} ({len(lines)})', *(f'• {line[:110]}' for line in lines[:MAX_LINES]), *more]))
    # Telegram takes 4,096 characters.
    return '\n\n'.join(part[:2000] for part in parts)


def send(text: str) -> None:
    subprocess.run([ROOT / 'scripts/send_telegram_message.sh', '--message', text], check=True, timeout=60)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--dry-run', action='store_true', help='print the message; send and remember nothing')
    args = parser.parse_args()
    now = datetime.now(timezone.utc)
    try:
        with closing(sqlite3.connect(f'{DB.as_uri()}?mode=ro', uri=True, timeout=30)) as db:
            found = problems(db, now)
        found |= sync_problem(DB, MARKET_DB, now)
    except (sqlite3.Error, OSError) as exc:
        found = {'database': f'Không đọc được dữ liệu vĩ mô: {exc}'}
    known = json.loads(STATE.read_text()) if STATE.exists() else {}
    if 'database' in found:
        found = known | found  # nothing else could be checked
    text = message(found, known)
    print(f'{now:%Y-%m-%dT%H:%M:%SZ} problems={len(found)} changed={bool(text)}', flush=True)
    if args.dry_run:
        print(text)
        return
    if text:
        send(text)
    # Saved only once the message is out, so a failed one is sent again the next day.
    STATE.parent.mkdir(exist_ok=True)
    draft = STATE.with_suffix('.tmp')
    draft.write_text(json.dumps(found, ensure_ascii=False, indent=1))
    draft.replace(STATE)


if __name__ == '__main__':
    main()
