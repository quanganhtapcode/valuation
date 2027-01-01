"""Vietnam dashboard. Both the catalog and observations come from the same snapshot."""
from contextlib import closing
from pathlib import Path
import sqlite3

from backend.services.macro_monthly import OVERVIEW
from backend.services.macro_series import ENDED, GROUP_NAMES, SERIES

HIGHLIGHTS = OVERVIEW + (
    'VN_GDP_YOY', 'VN_GDP_YTD', 'VN_UNEMPLOYMENT', 'VN_WAGE', 'VN_PPI',
    'VN_GDP_GROWTH', 'VN_GDP_CAPITA', 'VN_GNI_VND', 'VN_POPULATION', 'VN_MIN_WAGE',
    'VN_INTERBANK_ON', 'VN_INTERBANK_3M', 'VN_BOND_10Y', 'VN_GOLD_SJC_SELL',
)
PREFIXES = ('VN_', 'USDVND')
GROUPS = {'overview': ('Tổng quan', 'Overview')}
GROUPS.update({key: label for key, label in GROUP_NAMES.items()
               if any(code.startswith(PREFIXES) and s.group == key for code, s in SERIES.items())})


def vietnam_report(path: str, group: str) -> dict:
    with closing(sqlite3.connect(Path(path).resolve().as_uri() + '?mode=ro', uri=True)) as db:
        db.execute('BEGIN')
        catalog = {
            code: (group_id, frequency, vi, en, unit_vi, unit_en)
            for code, group_id, frequency, vi, en, unit_vi, unit_en in db.execute(
                """SELECT symbol, group_id, frequency, name_vi, name_en, unit_vi, unit_en
                   FROM macro_catalog""")
            if code.startswith(PREFIXES)
        }
        codes = HIGHLIGHTS if group == 'overview' else SERIES
        items = []
        for code in codes:
            if code not in catalog:
                continue
            group_id, frequency, vi, en, unit_vi, unit_en = catalog[code]
            if group != 'overview' and group_id != group:
                continue
            values = dict(db.execute(
                'SELECT date, close FROM macro_series WHERE symbol = ? ORDER BY date', (code,)))
            if values:
                items.append({
                    'code': code, 'frequency': frequency, 'values': values,
                    'name': [vi.split(' · ')[0].replace(' (S&P Global)', ''),
                             en.split(' · ')[0].replace(' (S&P Global)', '')],
                    'unit': [unit_vi, unit_en], 'latest': max(values), 'ended': code in ENDED,
                })
    return {'groups': [{'id': key, 'label': label} for key, label in GROUPS.items()],
            'items': items}
