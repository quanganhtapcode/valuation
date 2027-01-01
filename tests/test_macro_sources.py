import sqlite3
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts/fetch"))

import macro_history
import macro_sources
import vietnam_macro
from backend.services.macro_names import MACRO_SERIES


class MacroSourceTests(unittest.TestCase):
    def test_every_series_has_a_name(self):
        derived = {"CNYVND=X", "JPYVND=X"}
        symbols = {*vietnam_macro.ALL_SYMBOLS, *macro_history._DIRECT_SYMBOLS, *derived}
        self.assertEqual(symbols, set(MACRO_SERIES))

    def test_period_end(self):
        for label, day in {"2024": date(2024, 12, 31), "Q3/26": date(2026, 9, 30), "2/24": date(2024, 2, 29),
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
