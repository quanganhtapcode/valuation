from collections import Counter
import sqlite3
import sys
import tempfile
import unittest
from datetime import date, datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts/fetch"))

import macro_bulk
import macro_history
import macro_sources
import macro_standard
import nso
import ssi_history
import vietnam_macro
from backend.services.macro_detail import PAGES, SSI, Cells
from backend.services.macro_names import CROSS_CURRENCIES, MACRO_SERIES
from backend.services.macro_series import GROUPS, SERIES


class MacroSourceTests(unittest.TestCase):
    def test_every_series_has_a_name(self):
        derived = {"CNYVND=X", "JPYVND=X"}
        symbols = {*vietnam_macro.ALL_SYMBOLS, *macro_bulk.SYMBOLS, *(f"CROSS:{code}VND" for code in CROSS_CURRENCIES),
                   *macro_history._DIRECT_SYMBOLS, *derived}
        self.assertEqual(symbols - set(PAGES) - set(nso.SYMBOLS), set(MACRO_SERIES))  # details are named in macro_detail

    def test_standard_series(self):
        sizes = Counter(series.group for series in SERIES.values())
        self.assertEqual(set(sizes), set(GROUPS))
        self.assertLessEqual(max(sizes.values()), 50, sizes)  # one download takes at most 50 symbols
        for code, series in SERIES.items():
            self.assertRegex(code, r"^[A-Z0-9_]{3,40}$")
            self.assertTrue(series.vi and series.en, code)
            for symbol, _ in series.sources:
                self.assertTrue(symbol in MACRO_SERIES or symbol in PAGES or symbol.removeprefix("SSI:") in SSI
                                or symbol in nso.SYMBOLS, symbol)

    def test_trading_day_of_an_evening_open(self):
        evening = 1798754400  # 31 December 2026, 22:00
        bars = [{"v": [evening, 1, 1, 1, 26005.0]}]
        self.assertEqual(vietnam_macro.normalize_bars(bars)[0][0], "2026-12-31")
        self.assertEqual(vietnam_macro.normalize_bars(bars, True)[0][0], "2027-01-01")

    def test_workbook_cells(self):
        grid = [(None, datetime(2024, 1, 1), datetime(2024, 2, 1), "Q3-2024"), ("Chè", 5, 0, 7.5)]
        self.assertEqual(ssi_history.read_series(grid, Cells("s", 1, 2)), [("2024-01-01", 5.0), ("2024-09-01", 7.5)])
        adding_up = [("Q1-2024", 10), ("Q2-2024", 25), ("Q4-2024", 70), ("Q1-2025", 12)]
        self.assertEqual(ssi_history.read_series(adding_up, Cells("s", "A", "B", True)),
                         [("2024-03-01", 10.0), ("2024-06-01", 15.0), ("2025-03-01", 12.0)])

    def test_periods(self):
        rows = [("1990-12-01", 2404.0), ("2026-10-01", 1.0), ("2026-11-01", 2.0)]
        self.assertEqual(macro_standard.to_periods(rows, "M", 10), {"2026-10-31": 10.0, "2026-11-30": 20.0})
        self.assertEqual(macro_standard.to_periods([(date.today().isoformat(), 1.0)], "Y", 1), {})
        # A year that is not over yet has no yearly value.
        quarters = [("2025-09-30", 7.8), ("2025-12-31", 8.0), ("2026-03-31", 8.2), ("2026-06-30", 8.2)]
        self.assertEqual(macro_standard.to_periods(quarters, "Y", 1), {"2025-12-31": 8.0})

    def test_sources_merge_only_when_they_agree(self):
        days = [f"2026-0{month}-28" for month in range(1, 8)]
        main = [(day, 100.0 + index) for index, day in enumerate(days[:5])]
        data = {"main": main, "close": [(day, value + 0.1) for day, value in main] + [(days[5], 200.0)],
                "far": [(day, value * 1.2) for day, value in main] + [(days[6], 300.0)]}
        series = next(iter(SERIES.values()))._replace(frequency="M", group="test", sources=(("main", 1), ("close", 1), ("far", 1)))
        with self.assertLogs(macro_standard.LOGGER, "WARNING"):
            merged = macro_standard.merge("X", series, data.__getitem__)
        self.assertEqual(list(merged), ["2026-01-31", "2026-02-28", "2026-03-31", "2026-04-30", "2026-05-31", "2026-06-30"])
        self.assertEqual([value for value, _ in merged.values()], [100.0, 101.0, 102.0, 103.0, 104.0, 200.0])

    def test_daily_sources_do_not_alternate(self):
        data = {"main": [("2026-01-05", 1.0), ("2026-01-07", 1.0)], "other": [(f"2026-01-0{day}", 2.0) for day in range(4, 9)]}
        series = next(iter(SERIES.values()))._replace(frequency="D", group="test", sources=(("main", 1), ("other", 1)))
        self.assertEqual(sorted(macro_standard.merge("X", series, data.__getitem__)), ["2026-01-04", "2026-01-05", "2026-01-07", "2026-01-08"])

    def test_aristock_chart(self):
        page = '<div data-chart="{&quot;x&quot;:[&quot;10/2026&quot;,&quot;11/2026&quot;],&quot;s&quot;:[{&quot;y&quot;:[0,5.5]}]}">'
        self.assertEqual(macro_sources.parse_aristock(page), [("2026-10-31", 0.0), ("2026-11-30", 5.5)])
        self.assertEqual(macro_sources.parse_aristock(page, zero_is_missing=True), [("2026-11-30", 5.5)])

    def test_period_end(self):
        for label, day in {"2024": date(2024, 12, 31), "Q3/26": date(2026, 9, 30), "2/24": date(2024, 2, 29), "Q2/2013": date(2013, 6, 30), "31/12/2026": date(2026, 12, 31),
                           "Q4/84": date(1984, 12, 31), "1/90": date(1990, 1, 31), "2026-12-25": date(2026, 12, 25)}.items():
            self.assertEqual(macro_sources.period_end(label), day)
        with self.assertRaises(ValueError):
            macro_sources.period_end("H1/24")

    def test_fireant_rows_are_dated_sorted_and_start_after_the_unit_change(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "f.sqlite"
            with sqlite3.connect(path) as db:
                db.execute("CREATE TABLE macro_data (indicator_id, date, value)")
                db.executemany("INSERT INTO macro_data VALUES (89, ?, ?)", [("1999", 274553), ("1997", 19.27), ("1998", 255921)])
            db.close()
            self.assertEqual(macro_sources.read_fireant("FIREANT:CONSUMER_SPENDING", path),
                             [("1998-12-31", 255921.0), ("1999-12-31", 274553.0)])

    def test_exchange_rate_glitches_are_dropped_but_moves_stay(self):
        rows = [(str(day), value) for day, value in enumerate([19000, 19010, 189, 19030, 19040, 20400, 20410, 20420, 20430])]
        self.assertEqual([value for _, value in macro_history._drop_glitches(rows)],
                         [19000, 19010, 19030, 19040, 20400, 20410, 20420, 20430])


if __name__ == "__main__":
    unittest.main()
