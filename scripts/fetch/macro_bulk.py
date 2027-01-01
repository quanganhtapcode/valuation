"""Sources that answer with many macro series at once: the ECB and the World Bank."""
from __future__ import annotations

from calendar import monthrange
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
import io
import logging
from pathlib import Path
import re
import sys
import time

import requests

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from backend.services.macro_names import ECB_CURRENCIES  # noqa: E402
from macro_sources import HEADERS  # noqa: E402
import nso  # noqa: E402

LOGGER = logging.getLogger(__name__)
Series = dict[str, list[tuple[str, float]]]
Saved = tuple[date, date] | None  # first and last day already stored

ECB_START = date(1999, 1, 4)
# Yahoo already covers EUR, JPY, CNY, THB, KRW and SGD.
ECB = tuple(f'ECB:USD{code}' for code in ECB_CURRENCIES)

# Symbol: column title in the World Bank "Pink Sheet" of monthly prices.
PINK = {
    'PINK:CRUDE_AVG': 'Crude oil, average', 'PINK:CRUDE_BRENT': 'Crude oil, Brent', 'PINK:CRUDE_DUBAI': 'Crude oil, Dubai',
    'PINK:CRUDE_WTI': 'Crude oil, WTI', 'PINK:COAL_AUSTRALIA': 'Coal, Australian', 'PINK:COAL_SOUTH_AFRICA': 'Coal, South African',
    'PINK:GAS_US': 'Natural gas, US', 'PINK:GAS_EUROPE': 'Natural gas, Europe', 'PINK:LNG_JAPAN': 'Liquefied natural gas, Japan',
    'PINK:COCOA': 'Cocoa', 'PINK:COFFEE_ARABICA': 'Coffee, Arabica', 'PINK:COFFEE_ROBUSTA': 'Coffee, Robusta',
    'PINK:TEA': 'Tea, avg 3 auctions', 'PINK:COCONUT_OIL': 'Coconut oil', 'PINK:FISH_MEAL': 'Fish meal',
    'PINK:PALM_OIL': 'Palm oil', 'PINK:SOYBEANS': 'Soybeans', 'PINK:SOYBEAN_OIL': 'Soybean oil',
    'PINK:SOYBEAN_MEAL': 'Soybean meal', 'PINK:MAIZE': 'Maize', 'PINK:RICE_VIETNAM_5': 'Rice, Viet Namese 5%',
    'PINK:RICE_THAI_5': 'Rice, Thai 5%', 'PINK:RICE_THAI_25': 'Rice, Thai 25%', 'PINK:WHEAT_US': 'Wheat, US HRW',
    'PINK:BEEF': 'Beef', 'PINK:CHICKEN': 'Chicken', 'PINK:SUGAR': 'Sugar, world', 'PINK:LOGS_MALAYSIA': 'Logs, Malaysian',
    'PINK:SAWNWOOD_MALAYSIA': 'Sawnwood, Malaysian', 'PINK:COTTON': 'Cotton, A Index', 'PINK:RUBBER_TSR20': 'Rubber, TSR20',
    'PINK:RUBBER_RSS3': 'Rubber, RSS3', 'PINK:DAP': 'DAP', 'PINK:UREA': 'Urea', 'PINK:POTASH': 'Potassium chloride',
    'PINK:PHOSPHATE': 'Phosphate rock', 'PINK:ALUMINIUM': 'Aluminum', 'PINK:IRON_ORE': 'Iron ore, cfr spot',
    'PINK:COPPER': 'Copper', 'PINK:LEAD': 'Lead', 'PINK:TIN': 'Tin', 'PINK:NICKEL': 'Nickel', 'PINK:ZINC': 'Zinc',
    'PINK:GOLD': 'Gold', 'PINK:SILVER': 'Silver', 'PINK:PLATINUM': 'Platinum',
}

# World Bank yearly indicators for Vietnam; the symbol is WB: and the code with underscores.
WORLD_BANK = {'WB:' + code.replace('.', '_'): code for code in (
    'NV.AGR.TOTL.ZS', 'NV.IND.TOTL.ZS', 'NV.IND.MANF.ZS', 'NV.SRV.TOTL.ZS', 'NE.CON.PRVT.ZS', 'NE.CON.GOVT.ZS',
    'NE.GDI.TOTL.ZS', 'NY.GNS.ICTR.ZS', 'NE.EXP.GNFS.ZS', 'NE.IMP.GNFS.ZS', 'NE.TRD.GNFS.ZS', 'NY.GDP.PCAP.KD.ZG',
    'NY.GNP.PCAP.CD', 'SL.GDP.PCAP.EM.KD', 'NY.GDP.DEFL.KD.ZG', 'FP.CPI.TOTL.ZG', 'FR.INR.LEND', 'FR.INR.RINR',
    'FM.LBL.BMNY.GD.ZS', 'FS.AST.PRVT.GD.ZS', 'FB.AST.NPER.ZS', 'FB.BNK.CAPA.ZS', 'FI.RES.TOTL.MO', 'PA.NUS.FCRF',
    'PA.NUS.PPP', 'BX.KLT.DINV.CD.WD', 'BX.KLT.DINV.WD.GD.ZS', 'DT.DOD.DECT.GN.ZS', 'DT.DOD.DSTC.CD',
    'DT.TDS.DECT.EX.ZS', 'CM.MKT.LCAP.CD', 'CM.MKT.LCAP.GD.ZS', 'SP.POP.GROW', 'SP.URB.TOTL.IN.ZS',
    'SP.POP.1564.TO.ZS', 'SP.POP.65UP.TO.ZS', 'SP.DYN.TFRT.IN', 'SP.DYN.LE00.IN', 'SL.AGR.EMPL.ZS', 'SL.IND.EMPL.ZS',
    'SL.SRV.EMPL.ZS', 'SI.POV.GINI', 'SI.POV.NAHC', 'TX.VAL.TECH.CD', 'TX.VAL.TECH.MF.ZS', 'GB.XPD.RSDV.GD.ZS',
    'IT.NET.USER.ZS', 'EG.USE.ELEC.KH.PC', 'EG.ELC.RNEW.ZS', 'NY.GDP.MKTP.KD.ZG', 'NY.GDP.MKTP.CD', 'NY.GDP.MKTP.CN',
    'NY.GDP.PCAP.CD', 'NY.GDP.PCAP.PP.CD', 'NE.CON.PRVT.CN',
)}


def _get(url: str, timeout: float = 30, retries: int = 3, **options) -> requests.Response:
    for attempt in range(retries):
        try:
            response = requests.get(url, headers=HEADERS, timeout=timeout, **options)
            response.raise_for_status()
            return response
        except requests.RequestException:
            if attempt + 1 == retries:
                raise
            time.sleep(2 * (attempt + 1))


def _add(series: Series, symbol: str, day: str, value) -> None:
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        series.setdefault(symbol, []).append((day, float(value)))


def fetch_ecb(saved: Saved) -> Series:
    """ECB reference rates, turned by Frankfurter into units per US dollar."""
    start = saved[1] - timedelta(days=10) if saved else ECB_START
    payload = _get(f'https://api.frankfurter.dev/v1/{start.isoformat()}..', timeout=60,
                   params={'base': 'USD', 'symbols': ','.join(ECB_CURRENCIES)}).json()
    series: Series = {}
    for day, rates in sorted(payload['rates'].items()):
        for code, value in rates.items():
            # A range starts with the last quote before it, which may be earlier than asked for.
            _add(series, f'ECB:USD{code}', day, value)
    return series


def parse_pink(content: bytes) -> Series:
    from openpyxl import load_workbook

    rows = list(load_workbook(io.BytesIO(content), read_only=True)['Monthly Prices'].values)
    titles = next(index for index, row in enumerate(rows) if row[1] and str(row[1]).startswith('Crude oil'))
    # Footnote stars follow some names.
    columns = {re.sub(r'[\s*]+$', '', str(title)): index for index, title in enumerate(rows[titles]) if title}
    missing = [title for title in PINK.values() if title not in columns]
    if missing:
        raise ValueError(f'Pink Sheet columns changed: {missing}')
    series: Series = {}
    for row in rows[titles + 1:]:
        month = re.fullmatch(r'(\d{4})M(\d{2})', str(row[0] or ''))
        if month:
            year, number = int(month[1]), int(month[2])
            day = date(year, number, monthrange(year, number)[1]).isoformat()
            for symbol, title in PINK.items():
                _add(series, symbol, day, row[columns[title]] or None)  # a few gaps are written as 0
    return series


def fetch_pink(saved: Saved) -> Series:
    # The file moves to a new address every year; the page links to the current one.
    page = _get('https://www.worldbank.org/en/research/commodity-markets').text
    link = re.search(r'https?://[^"]*CMO-Historical-Data-Monthly\.xlsx', page)
    if not link:
        raise ValueError('No link to the Pink Sheet')
    return parse_pink(_get(link[0], timeout=60).content)


def fetch_world_bank(saved: Saved) -> Series:
    def one(item):
        symbol, code = item
        payload = _get(f'https://api.worldbank.org/v2/country/VNM/indicator/{code}', params={'format': 'json', 'per_page': 200}).json()
        return symbol, sorted((f"{row['date']}-12-31", float(row['value'])) for row in payload[1] if row['value'] is not None)

    with ThreadPoolExecutor(max_workers=4) as pool:
        return dict(pool.map(one, WORLD_BANK.items()))


def fetch_nso(saved: Saved) -> Series:
    return nso.fetch(saved, _get)


# Name: (symbols, fetcher, days to wait between two fetches).
SOURCES = {
    'ecb': (ECB, fetch_ecb, 0),
    'pink-sheet': (tuple(PINK), fetch_pink, 3),
    'world-bank': (tuple(WORLD_BANK), fetch_world_bank, 7),
    'nso': (nso.SYMBOLS, fetch_nso, 2),
}
SYMBOLS = tuple(symbol for symbols, _, _ in SOURCES.values() for symbol in symbols)
