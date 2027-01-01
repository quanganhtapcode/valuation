"""Vietnam macro series from Algolab, AriStock and the local FireAnt database."""
from __future__ import annotations

from calendar import monthrange
from datetime import date, datetime, timezone
from html import unescape
import json
import math
from pathlib import Path
import re
import sqlite3

import requests

FIREANT_DB = Path(__file__).resolve().parents[2] / 'data/sqlite/fireant_macro.sqlite'
START = date(2007, 1, 1)
HEADERS = {'User-Agent': 'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/124.0.0.0 Safari/537.36'}

ALGOLAB = tuple('ALGO:VN_' + code for code in (
    'VNIBOR_VND_VNIBOR_VND_ON', 'VNIBOR_VND_VNIBOR_VND_1_WEEK',
    'VNIBOR_VND_VNIBOR_VND_1_MONTH', 'VNIBOR_VND_VNIBOR_VND_3_MONTH',
    'KEY_RATES_LAI_SUAT_TAI_CAP_VON', 'KEY_RATES_LAI_SUAT_TAI_CHIET_KHAU',
    'DEPOSIT_VCB_12M', 'DEPOSIT_BID_12M', 'DEPOSIT_CTG_12M',
    'DEPOSIT_AGRIBANK_12M', 'DEPOSIT_MBB_12M', 'DEPOSIT_ACB_12M',
    'FX_RATE_TY_GIA_TU_DO', 'FX_RATE_TY_GIA_LIEN_NGAN_HANG',
    'FX_RATE_GIA_BAN_NHTM_VCB', 'FX_RATE_TY_GIA_SBV_TRUNG_TAM',
    'CPI_YOY_HEADLINE_CPI_YOY', 'CPI_MOM_HEADLINE_CPI', 'IIP_IIP_YOY', 'IIP_IIP_MOM',
    'GRP_CORP_BOND_ISSUANCE', 'GRP_CORP_BOND_MATURITY',
))

# AriStock writes month labels for its monthly and quarterly charts, day labels for the others.
ARISTOCK = {
    'ARISTOCK:VN-CREDIT-M-YTD': '%m/%Y', 'ARISTOCK:VN-CREDIT-YTD': '%m/%Y',
    'ARISTOCK:VN-REFI-RATE': '%d/%m/%Y', 'ARISTOCK:VN-REDISCOUNT-RATE': '%d/%m/%Y',
    'ARISTOCK:VN-DEP12-BIG4': '%d/%m/%Y', 'ARISTOCK:VN-USDVND-FREE-BUY': '%d/%m/%Y',
    'ARISTOCK:VN-USDVND-FREE': '%d/%m/%Y',
}

# FireAnt indicators no other source here covers. Its GDP levels by sector are left out:
# they mix price bases and cumulative figures (2021, 2025 and 2026 jump).
FIREANT = {
    'FIREANT:GDP_USD': 1, 'FIREANT:GDP_PER_CAPITA': 22, 'FIREANT:GDP_PER_CAPITA_PPP': 23,
    'FIREANT:GDP_GROWTH_FULL_YEAR': 26, 'FIREANT:CPI_TRANSPORT': 27,
    'FIREANT:CAR_REGISTRATIONS': 39, 'FIREANT:INVENTORY_CHANGE': 40, 'FIREANT:CORRUPTION_INDEX': 43,
    'FIREANT:ELECTRICITY': 46, 'FIREANT:EMPLOYED': 47, 'FIREANT:PMI': 51,
    'FIREANT:MANUFACTURING_YOY': 52, 'FIREANT:MINING_YOY': 53, 'FIREANT:CAPITAL_FLOWS': 55,
    'FIREANT:CRUDE_OIL_OUTPUT': 56, 'FIREANT:LABOUR_PARTICIPATION': 66, 'FIREANT:UNEMPLOYED': 71,
    'FIREANT:YOUTH_UNEMPLOYMENT': 75, 'FIREANT:M2': 87, 'FIREANT:CONSUMER_SPENDING': 89,
    'FIREANT:CORPORATE_TAX': 93, 'FIREANT:INCOME_TAX': 94, 'FIREANT:VAT': 95,
    'FIREANT:SOCIAL_INSURANCE': 96, 'FIREANT:SOCIAL_INSURANCE_COMPANY': 97,
    'FIREANT:SOCIAL_INSURANCE_EMPLOYEE': 98,
    'FIREANT:INTERBANK_2W': 103, 'FIREANT:INTERBANK_6M': 109, 'FIREANT:INTERBANK_9M': 111,
    'FIREANT:INTERBANK_VOLUME_ON': 100, 'FIREANT:INTERBANK_VOLUME_1W': 102,
    'FIREANT:INTERBANK_VOLUME_2W': 104, 'FIREANT:INTERBANK_VOLUME_1M': 106,
    'FIREANT:INTERBANK_VOLUME_3M': 108, 'FIREANT:INTERBANK_VOLUME_6M': 110,
    'FIREANT:INTERBANK_VOLUME_9M': 112,
}
# Consumer spending before 1998 is in another unit.
FIREANT_START = {'FIREANT:CONSUMER_SPENDING': '1998-01-01'}

SYMBOLS = (*ALGOLAB, *ARISTOCK, *FIREANT)


def _rows(observations, start: date = START) -> list[tuple[str, float]]:
    today = date.today()
    rows = {day.isoformat(): float(value) for day, value in observations
            if value is not None and start <= day <= today and math.isfinite(float(value))}
    if not rows:
        raise ValueError('No valid observations')
    return sorted(rows.items())


def _month_end(year: int, month: int) -> date:
    return date(year, month, monthrange(year, month)[1])


def fetch_algolab(symbol: str, timeout: float) -> list[tuple[str, float]]:
    response = requests.get('https://algolab.vn/api/tv/history', headers=HEADERS, timeout=timeout, params={
        'symbol': symbol.removeprefix('ALGO:'), 'resolution': 'D',
        'from': int(datetime(2007, 1, 1, tzinfo=timezone.utc).timestamp()),
        'to': int(datetime.now(timezone.utc).timestamp()),
    })
    response.raise_for_status()
    payload = response.json()
    if payload.get('s') != 'ok' or len(payload.get('t', ())) != len(payload.get('c', ())):
        raise ValueError('Unexpected Algolab history format')
    return _rows((datetime.fromtimestamp(timestamp, timezone.utc).date(), value)
                 for timestamp, value in zip(payload['t'], payload['c']))


def parse_aristock(page: str, label_format: str) -> list[tuple[str, float]]:
    match = re.search(r'data-chart="([^"]+)"', page)
    if not match:
        raise ValueError('Missing public AriStock chart')
    payload = json.loads(unescape(match.group(1)))
    dates, values = payload['x'], payload['s'][0]['y']
    if len(dates) != len(values):
        raise ValueError('Unexpected AriStock history format')
    days = [datetime.strptime(label, label_format).date() for label in dates]
    if '%d' not in label_format:
        days = [_month_end(day.year, day.month) for day in days]
    return _rows(zip(days, values))


def fetch_aristock(symbol: str, timeout: float) -> list[tuple[str, float]]:
    slug = symbol.removeprefix('ARISTOCK:').lower()
    response = requests.get(f'https://aristock.vn/vi-mo/{slug}', headers=HEADERS, timeout=timeout)
    response.raise_for_status()
    return parse_aristock(response.text, ARISTOCK[symbol])


def period_end(label: str) -> date:
    """Last day of a FireAnt period: '2025', 'Q3/26', '11/26' or '2026-12-25'."""
    if re.fullmatch(r'\d{4}', label):
        return date(int(label), 12, 31)
    if re.fullmatch(r'\d{4}-\d{2}-\d{2}', label):
        return date.fromisoformat(label)
    match = re.fullmatch(r'(Q?)(\d{1,2})/(\d{2})', label)
    if not match:
        raise ValueError(f'Unknown period {label}')
    year = int(match.group(3))
    year += 2000 if 2000 + year <= date.today().year else 1900
    return _month_end(year, int(match.group(2)) * (3 if match.group(1) else 1))


def read_fireant(symbol: str, path: Path = FIREANT_DB) -> list[tuple[str, float]]:
    with sqlite3.connect(f'file:{path}?mode=ro', uri=True, timeout=30) as db:
        rows = db.execute('SELECT date, value FROM macro_data WHERE indicator_id = ?', (FIREANT[symbol],)).fetchall()
    start = date.fromisoformat(FIREANT_START.get(symbol, '1900-01-01'))
    return _rows(((period_end(label), value) for label, value in rows), start)


def fetch(symbol: str, timeout: float) -> list[tuple[str, float]]:
    if symbol in FIREANT:
        return read_fireant(symbol)
    return fetch_algolab(symbol, timeout) if symbol.startswith('ALGO:') else fetch_aristock(symbol, timeout)
