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
from backend.services import macro_aristock
from backend.services.macro_detail import PAGES, SSI, Cells
from backend.services.macro_names import CROSS_CURRENCIES, MACRO_SERIES
from backend.services.macro_series import GROUPS, SERIES


class MacroSourceTests(unittest.TestCase):
    def test_every_series_has_a_name(self):
        derived = {"CNYVND=X", "JPYVND=X"}
        symbols = {*vietnam_macro.ALL_SYMBOLS, *macro_bulk.SYMBOLS, *(f"CROSS:{code}VND" for code in CROSS_CURRENCIES),
                   *macro_history._DIRECT_SYMBOLS, *derived}
        self.assertEqual(symbols - set(PAGES) - set(macro_aristock.PAGES) - set(nso.SYMBOLS), set(MACRO_SERIES))  # details are named in macro_detail

    def test_rest_of_aristock(self):
        pages = macro_aristock.PAGES
        self.assertFalse(set(pages) & set(PAGES))
        self.assertFalse(set(pages.values()) & macro_aristock.SKIPPED)
        sources = Counter(symbol for series in SERIES.values() for symbol, _ in series.sources)
        self.assertEqual({symbol: sources[symbol] for symbol in pages}, dict.fromkeys(pages, 1))  # every page in one series
        self.assertLessEqual(set(macro_aristock.BACKUPS) | set(macro_aristock.ENDED), set(SERIES))
        for code, backups in macro_aristock.BACKUPS.items():
            # Another source comes first.
            self.assertNotIn(SERIES[code].sources[0][0], pages, code)
            self.assertEqual([symbol for symbol, _ in SERIES[code].sources[-len(backups):]], [item[2:].partition("*")[0] for item in backups])
        self.assertEqual(SERIES["WORLD_CORN_D"].sources[-1], ("ARISTOCK:CM-CORN", 100.0))
        self.assertIn("ARISTOCK:VN-OMO-REPO-T7-RATE", macro_sources.SLOW)
        self.assertNotIn("ARISTOCK:CM-ZINC", macro_sources.SLOW)

    def test_shifted_days_join_only_on_the_same_path(self):
        db = sqlite3.connect(":memory:")
        self.addCleanup(db.close)
        macro_standard.prepare(db)
        saved = [(f"2026-01-{day:02}", 3.0) for day in range(1, 30, 6)]
        vietnam_macro.save_series(db, "X", saved)
        moved = [(f"2026-01-{day:02}", 3.0) for day in range(2, 31, 6)]
        for wrong in ([(day, 4.0) for day, _ in moved], moved[-2:], [("2026-03-01", 3.0), ("2026-03-07", 3.0)]):
            with self.assertRaises(ValueError):
                vietnam_macro.save_series(db, "X", wrong)
        self.assertEqual(vietnam_macro.save_series(db, "X", moved), 5)

    def test_filters_keep_real_jumps(self):
        rows = [("2026-01-05", 100.0), ("2026-01-06", 130.0), ("2026-01-07", 101.0)]
        for code, left in (("FX_BTCUSD_D", 3), ("FX_USDTWD_D", 2)):
            self.assertEqual(len(macro_standard.merge(code, SERIES[code], lambda _: rows)), left)

    def test_standard_series(self):
        sizes = Counter(series.group for series in SERIES.values())
        self.assertEqual(set(sizes), set(GROUPS))
        self.assertLessEqual(max(sizes.values()), 50, sizes)  # one download takes at most 50 symbols
        for code, series in SERIES.items():
            self.assertRegex(code, r"^[A-Z0-9_]{3,40}$")
            self.assertTrue(series.vi and series.en and all(series.unit), code)
            for symbol, _ in series.sources:
                self.assertTrue(symbol in MACRO_SERIES or symbol in PAGES or symbol in macro_aristock.PAGES or symbol.removeprefix("SSI:") in SSI
                                or symbol in nso.SYMBOLS or symbol.startswith("CALC:"), symbol)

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
        data = {"main": [(f"2026-01-{day:02}", 1.0) for day in (5, 7, 8, 9)],
                "other": [(f"2026-01-{day:02}", 1.01) for day in range(4, 11)]}
        series = next(iter(SERIES.values()))._replace(frequency="D", group="test", sources=(("main", 1), ("other", 1)))
        merged = macro_standard.merge("X", series, data.__getitem__)
        self.assertEqual(sorted(merged), [f"2026-01-{day:02}" for day in (4, 5, 7, 8, 9, 10)])
        self.assertEqual(merged["2026-01-05"][0], 1.0)

    def test_secondary_sources_cannot_validate_each_other(self):
        days = [f"2024-{month:02}-01" for month in range(1, 12)]
        data = {"a": [(day, 10) for day in days[:4]], "b": [(day, 10) for day in days[:9]],
                "c": [(day, 10) for day in days[3:]]}
        series = SERIES["VN_CPI_YOY_M"]._replace(sources=tuple((key, 1) for key in data))
        with self.assertLogs(macro_standard.LOGGER, "WARNING"):
            merged = macro_standard.merge("X", series, data.__getitem__)
        self.assertEqual(len(merged), 9)
        self.assertNotIn("2024-10-31", merged)

    def test_bad_observations_are_not_published(self):
        for day, value in [("2024-02-30", 1), ("2024-02-01", float("inf")), ("2024-02-01", float("nan"))]:
            with self.assertRaises(ValueError):
                macro_standard.to_periods([(day, value)], "M", 1)

    def test_credit_frequency_and_history(self):
        monthly = SERIES["VN_CREDIT_VS_DEC_M"]
        quarterly = SERIES["VN_CREDIT_VS_DEC_Q"]
        self.assertEqual((monthly.frequency, quarterly.frequency), ("M", "Q"))
        self.assertNotIn("VN_CREDIT_GROWTH_YTD", SERIES)
        self.assertIn(("SSI:VN_CREDIT_GROWTH_YTD", 1), monthly.sources)
        merged = macro_standard.merge("VN_CREDIT_VS_DEC_Q", quarterly,
                                      lambda _: [("2013-12-31", 8.83), ("2014-12-31", 12.62)])
        self.assertEqual(len(merged), 2)

    def test_catalog_matches_observations_and_survives_bad_rebuild(self):
        from unittest.mock import patch

        db = sqlite3.connect(":memory:")
        self.addCleanup(db.close)
        macro_standard.prepare(db)
        db.executemany("INSERT INTO macro_raw VALUES (?,?,?)", [
            ("ECONOMICS:VNGDPYY", "2024-03-01", 5.0),
            ("ARISTOCK:VN-CREDIT-M-YTD", "2024-02-01", 0.0),
        ])
        subset = {key: SERIES[key] for key in ("VN_GDP_YOY_Q", "VN_CREDIT_VS_DEC_M")}
        with patch.object(macro_standard, "SERIES", subset):
            self.assertEqual(macro_standard.build(db), 2)
            self.assertEqual(macro_standard.build(db), 2)
            self.assertEqual(db.execute(
                "SELECT frequency, unit_vi, first_date, last_date, point_count FROM macro_catalog ORDER BY symbol"
            ).fetchall(), [("M", "%", "2024-02-29", "2024-02-29", 1),
                           ("Q", "%", "2024-03-31", "2024-03-31", 1)])
            db.execute("DELETE FROM macro_raw WHERE symbol='ECONOMICS:VNGDPYY'")
            db.commit()
            with self.assertLogs(macro_standard.LOGGER, "WARNING"), self.assertRaises(ValueError):
                macro_standard.build(db)
            self.assertEqual(db.execute("SELECT count(*) FROM macro_catalog").fetchone()[0], 2)
            self.assertEqual(db.execute("SELECT count(*) FROM macro_series").fetchone()[0], 2)

    def test_policy_rates_hold_between_decisions_but_not_after_the_last(self):
        self.assertEqual(macro_standard.hold({"2026-11-30": 3.0, "2027-02-28": 2.5}),
                         {"2026-11-30": 3.0, "2026-12-31": 3.0, "2027-01-31": 3.0, "2027-02-28": 2.5})
        rows = {"ALGO:VN_KEY_RATES_LAI_SUAT_TAI_CHIET_KHAU": [("2023-06-19", 3.0), ("2023-07-19", 3.0), ("2025-12-04", 3.0)],
                "ARISTOCK:VN-REDISCOUNT-RATE": [(f"2025-{month:02}-15", 3.0) for month in range(6, 13)] + [("2026-01-31", 3.0)]}
        merged = macro_standard.merge("VN_REDISCOUNT_RATE_M", SERIES["VN_REDISCOUNT_RATE_M"], lambda symbol: rows[symbol])
        self.assertEqual((min(merged), max(merged), len(merged)), ("2023-06-30", "2026-01-31", 32))

    def test_december_inflation_fills_the_year_to_date_gap(self):
        rows = {"ARISTOCK:VN-CPI-YTD": [(f"{year}-{month:02}-28", 2.0) for year in range(2020, 2026) for month in (10, 11, 12) if (year, month) != (2025, 12)],
                "CALC:VN_CPI_YTD": [(f"{year}-12-31", 3.48 if year == 2025 else 2.0) for year in range(2018, 2026)]}
        merged = macro_standard.merge("VN_CPI_VS_DEC_M", SERIES["VN_CPI_VS_DEC_M"], lambda symbol: rows[symbol])
        self.assertEqual(merged["2025-12-31"][0], 3.48)

    def test_calculated_series(self):
        import vietnam_macro

        db = sqlite3.connect(":memory:")
        self.addCleanup(db.close)
        macro_standard.prepare(db)
        central, deposits = "ALGO:VN_FX_RATE_TY_GIA_SBV_TRUNG_TAM", "ARISTOCK:VN-DEPOSITS"
        db.executemany("INSERT INTO macro_raw VALUES (?,?,?)", [
            (central, "2022-10-14", 23500), (central, "2024-10-31", 24243),
            (deposits, "2024-12-31", 200.0), (deposits, "2025-03-31", 205.0),
            ("ARISTOCK:VN-CPI-YTD", "2024-01-31", 0.3), ("ECONOMICS:VNIRYY", "2020-12-01", 0.19), ("ECONOMICS:VNIRYY", "2025-11-01", 3.58), ("ECONOMICS:VNIRYY", "2025-12-01", 3.48)])
        for _ in range(2):
            vietnam_macro.refresh_calculated(db)
        self.assertEqual(db.execute("SELECT * FROM macro_raw WHERE symbol LIKE 'CALC:%' ORDER BY symbol").fetchall(),
                         [("CALC:USDVND_CEILING", "2024-10-31", 25455.15), ("CALC:VN_CPI_YTD", "2025-12-31", 3.48), ("CALC:VN_DEPOSIT_GROWTH_YTD", "2025-03-31", 2.5)])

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
