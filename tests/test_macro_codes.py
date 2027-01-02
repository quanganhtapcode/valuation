"""The convention of macro codes, docs/macro-codes.md."""
from pathlib import Path
import sqlite3
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts/fetch'))

from backend.services.macro_series import ALIASES, GROUP_NAMES, MEASURES, SERIES, check_code
import fireant_macro
import macro_standard


class MacroCodesTest(unittest.TestCase):
    def test_every_code_follows_the_convention(self):
        for code, series in SERIES.items():
            self.assertEqual(check_code(code), series.frequency)
            self.assertIn(series.group, GROUP_NAMES)
        for code in ('GOLD', 'VN_CPI_YOY', 'XX_CPI_YOY_M', 'VN_cpi_M', 'VN__CPI_M', 'VN_M', 'VN_' + 'A' * 40 + '_M'):
            with self.assertRaises(ValueError, msg=code):
                check_code(code)

    def test_growth_codes_say_what_they_compare_with(self):
        """A percentage that compares two periods must name them, as YTD alone once had four meanings."""
        words = {'so với cùng kỳ': 'YOY', 'so với tháng trước': 'MOM', 'year over year': 'YOY', 'month over month': 'MOM',
                 'year to date against last year': 'YTD_YOY', 'against last December': 'VS_DEC'}
        for code, series in SERIES.items():
            self.assertFalse(code[:-2].endswith('_YTD') and series.unit[0] == '%', code)
            for word, measure in words.items():
                if word in series.vi or word in series.en:
                    self.assertIn(measure, MEASURES)
                    self.assertTrue(code[:-2].endswith(measure), f'{code}: {series.en}')

    def test_old_codes_lead_to_current_ones(self):
        self.assertEqual(len(ALIASES), 827)
        for old, new in ALIASES.items():
            self.assertNotIn(old, SERIES)
            self.assertIn(new, SERIES)

    def test_old_database_is_taken_over_with_its_sources(self):
        db = sqlite3.connect(':memory:')
        self.addCleanup(db.close)
        db.executescript("""
            CREATE TABLE macro_prices(symbol, date, close);
            CREATE TABLE macro_series(symbol, date, close, source);
            INSERT INTO macro_prices VALUES ('GC=F', '2026-01-02', 4000), ('ECONOMICS:VNIRYY', '2026-01-01', 3.5);
            INSERT INTO macro_series VALUES ('GOLD', '2026-01-02', 4000, 'Yahoo Finance');
        """)
        macro_standard.prepare(db)
        macro_standard.fetched_now(db, 'GC=F', '2026-01-02', 1)
        with self.assertLogs(macro_standard.LOGGER, 'WARNING'):
            self.assertEqual(macro_standard.build(db), 2)
        self.assertEqual(db.execute('SELECT symbol, value FROM macro_series ORDER BY symbol').fetchall(),
                         [('VN_CPI_YOY_M', 3.5), ('WORLD_GOLD_D', 4000)])
        self.assertEqual(db.execute("""SELECT area, source, status, old_symbol, fetched_at IS NULL FROM macro_catalog
                                       WHERE symbol = 'WORLD_GOLD_D'""").fetchone(), ('WORLD', 'Yahoo Finance', 'active', 'GOLD', 0))
        sources = db.execute("SELECT priority, source_symbol, script, point_count FROM macro_sources WHERE symbol = 'VN_CPI_YOY_M'").fetchall()
        self.assertEqual(sources[0], (1, 'ECONOMICS:VNIRYY', 'scripts/fetch/vietnam_macro.py', 1))
        self.assertEqual([count for *_, count in sources[1:]], [0] * (len(sources) - 1))

        db.execute("DELETE FROM macro_raw WHERE symbol = 'GC=F'")
        with self.assertLogs(macro_standard.LOGGER, 'WARNING'), self.assertRaises(ValueError):
            macro_standard.build(db)
        self.assertEqual(db.execute('SELECT count(*) FROM macro_series').fetchone()[0], 2)

    def test_fireant_periods_become_dates(self):
        db = sqlite3.connect(':memory:')
        self.addCleanup(db.close)
        fireant_macro._ensure_schema(db)
        db.execute("INSERT INTO macro_indicators(id, type, unit, frequency, source) VALUES (1, 'GDP', '', 'Hàng Quý', '\tMarkit ')")
        db.executemany('INSERT INTO macro_data VALUES (1, ?, 1)', [('Q3/26',), ('11/25',), ('2025',), ('2025-03-31',)])
        for _ in range(2):
            fireant_macro.standardize(db)
        self.assertEqual([day for day, in db.execute('SELECT date FROM macro_data ORDER BY date')],
                         ['2025-03-31', '2025-11-30', '2025-12-31', '2026-09-30'])
        self.assertEqual(db.execute('SELECT unit, frequency, source FROM macro_indicators').fetchone(), (None, 'Q', 'Markit'))


if __name__ == '__main__':
    unittest.main()
