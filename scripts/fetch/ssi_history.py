"""Load the history in SSI Research's macro workbook into macro_raw, once per workbook.

    .venv/bin/python scripts/fetch/ssi_history.py DU_LIEU_VI_MO_VIET_NAM_October_2024_SSIResearch.xlsx [--dry-run]

Series keep the symbol ``SSI:<code>``; backend/services/macro_detail.py says which cells they are.
"""
from __future__ import annotations

import argparse
from datetime import date, datetime
import logging
import math
from pathlib import Path
import re
import sqlite3
import sys
import warnings

from openpyxl import load_workbook
from openpyxl.utils import column_index_from_string

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(Path(__file__).resolve().parent)]

from backend.services.macro_detail import SSI, Cells  # noqa: E402
import macro_standard  # noqa: E402

LOGGER = logging.getLogger(__name__)
Grid = list[tuple]


def read_day(value) -> date | None:
    """A date cell, or the last month of a quarter written as Q3-2024."""
    if isinstance(value, datetime):
        return value.date()
    quarter = re.fullmatch(r'Q([1-4])-(\d{4})', value.strip()) if isinstance(value, str) else None
    return date(int(quarter[2]), int(quarter[1]) * 3, 1) if quarter else None


def read_series(grid: Grid, cells: Cells) -> list[tuple[str, float]]:
    """Zero stands for a missing figure in the workbook."""
    if isinstance(cells.values, int):
        pairs = zip(grid[cells.dates - 1], grid[cells.values - 1])
    else:
        days, values = (column_index_from_string(name) - 1 for name in (cells.dates, cells.values))
        pairs = ((row[days], row[values]) for row in grid)
    points = {day: float(value) for raw, value in pairs if (day := read_day(raw)) and isinstance(value, (int, float))
              and not isinstance(value, bool) and math.isfinite(value)}
    if cells.per_quarter:
        points = {day: value - (0 if day.month == 3 else points[day.replace(month=day.month - 3)])
                  for day, value in points.items() if value and (day.month == 3 or points.get(day.replace(month=day.month - 3)))}
    return [(day.isoformat(), float(f'{value:.12g}')) for day, value in sorted(points.items()) if value]


def read_workbook(path: Path) -> dict[str, list[tuple[str, float]]]:
    with warnings.catch_warnings():
        warnings.simplefilter('ignore')  # formatting openpyxl does not know
        book = load_workbook(path, data_only=True, read_only=True)
    grids = {name: list(book[name].iter_rows(values_only=True)) for name in {cells.sheet for cells in SSI.values()}}
    return {code: read_series(grids[cells.sheet], cells) for code, cells in SSI.items()}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('workbook', type=Path)
    parser.add_argument('--db', type=Path, default=ROOT / 'data/sqlite/macro_history.sqlite')
    parser.add_argument('--dry-run', action='store_true')
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format='%(asctime)s %(levelname)s %(message)s')
    found = read_workbook(args.workbook)
    empty = [code for code, rows in found.items() if len(rows) < 4]
    if empty:
        raise SystemExit(f'No figures for {", ".join(empty)}: is this the same workbook layout?')
    LOGGER.info('%d series, %d figures', len(found), sum(map(len, found.values())))
    if args.dry_run:
        return
    db = sqlite3.connect(args.db, timeout=30)
    try:
        macro_standard.prepare(db)
        with db:
            for code, rows in found.items():
                db.execute('DELETE FROM macro_raw WHERE symbol = ?', (f'SSI:{code}',))
                db.executemany('INSERT INTO macro_raw(symbol, date, close) VALUES (?, ?, ?)',
                               [(f'SSI:{code}', day, value) for day, value in rows])
                macro_standard.fetched_now(db, f'SSI:{code}', max(rows)[0], len(rows))
        macro_standard.build(db)
    finally:
        db.close()


if __name__ == '__main__':
    main()
