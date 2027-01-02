"""Vietnam dashboard. Both the catalog and observations come from the same snapshot."""
from contextlib import closing
from pathlib import Path
import sqlite3

from backend.services.macro_page import FOLDERS, SECTIONS
from backend.services.macro_page_cn import NAMES, UNITS


def vietnam_report(path: str, group: str) -> dict:
    with closing(sqlite3.connect(Path(path).resolve().as_uri() + '?mode=ro', uri=True)) as db:
        db.execute('BEGIN')
        catalog = {row[0]: row[1:] for row in db.execute(
            'SELECT symbol, frequency, name_vi, name_en, unit_vi, unit_en, status FROM macro_catalog')}
        items = []
        for code in SECTIONS[group]:
            if code not in catalog:
                continue
            frequency, vi, en, unit_vi, unit_en, status = catalog[code]
            values = dict(db.execute(
                'SELECT date, value FROM macro_series WHERE symbol = ? ORDER BY date', (code,)))
            if values:
                items.append({
                    'code': code, 'frequency': frequency, 'values': values,
                    'name': [vi.split(' · ')[0].replace(' (S&P Global)', ''),
                             en.split(' · ')[0].replace(' (S&P Global)', ''), NAMES[code]],
                    'unit': [unit_vi, unit_en, UNITS[unit_en]], 'latest': max(values), 'ended': status == 'ended',
                })
    return {'groups': [{'id': key, 'label': label, 'folder': folder}
                       for folder, sections in FOLDERS.items() for key, (label, _) in sections.items()],
            'items': items}
