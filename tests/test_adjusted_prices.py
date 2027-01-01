import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

from backend.updater import adjusted_prices as adjusted
from backend.updater import price_history

NIGHT = datetime(2026, 1, 9, 14, tzinfo=timezone.utc)


def item(closes, first=5):
    stamps = [datetime(2026, 1, first + i, tzinfo=timezone.utc).timestamp() for i in range(len(closes))]
    return {"symbol": "FPT", "t": stamps, "o": closes, "h": closes, "l": closes, "c": closes, "v": [1] * len(closes)}


class AdjustedPriceTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        for patcher in (patch.object(price_history, "db_file", lambda name: str(Path(folder.name) / f"{name}.db")),
                        patch.object(adjusted.time, "sleep")):
            patcher.start()
            self.addCleanup(patcher.stop)
        self.job = adjusted.AdjustedPriceUpdater(delay=0, retries=0)

    def update(self, *replies):
        with patch.object(adjusted, "_fetch_gap_chart", side_effect=[[reply] for reply in replies]) as fetch:
            result = self.job.fetch_and_store_symbol("FPT")
        return result, fetch.call_count

    def closes(self):
        return [row[3] for _, row in sorted(self.job.stored("FPT").items())]

    def test_new_session_is_added_without_a_full_fetch(self):
        self.update(item([10, 11]))
        result, calls = self.update(item([11, 12], first=6))
        self.assertTrue(result["success"])
        self.assertEqual((calls, self.closes()), (1, [10, 11, 12]))

    def test_adjustment_replaces_the_whole_series(self):
        self.update(item([10, 11, 12]))
        result, calls = self.update(item([6, 7], first=7), item([5, 5.5, 6, 7]))
        self.assertTrue(result["success"])
        self.assertEqual((calls, self.closes()), (2, [5, 5.5, 6, 7]))

    def test_short_reply_keeps_the_stored_series(self):
        self.update(item([10, 11, 12]))
        with self.assertLogs(price_history.logger, "ERROR"):
            result, _ = self.update(item([6, 7], first=7), item([6, 7], first=7))
        self.assertFalse(result["success"])
        self.assertEqual(self.closes(), [10, 11, 12])

    def test_unknown_old_price_is_null_and_still_matches(self):
        self.update({**item([10, 11, 12]), "c": [10, 0, 12]})
        self.assertEqual(self.closes(), [10, None, 12])
        result, calls = self.update({**item([10, 11, 12, 13]), "c": [10, 0, 12, 13]})
        self.assertEqual((calls, self.closes()), (1, [10, None, 12, 13]))

    def test_missing_chart_is_an_error_only_for_a_stored_symbol(self):
        empty = ValueError("Vietcap returned no chart series")
        with patch.object(adjusted, "_fetch_gap_chart", side_effect=empty):
            self.assertTrue(self.job.fetch_and_store_symbol("UTT")["success"])
        self.update(item([10, 11]))
        with patch.object(adjusted, "_fetch_gap_chart", side_effect=empty), self.assertLogs(price_history.logger, "ERROR"):
            self.assertFalse(self.job.fetch_and_store_symbol("FPT")["success"])

    def test_running_session_and_uneven_columns(self):
        bars = adjusted.parse_bars(item([1, 2, 3, 4, 5]), NIGHT.replace(hour=5))
        self.assertEqual(bars[-1]["date"], "2026-01-08")
        self.assertEqual(adjusted.parse_bars(item([1, 2, 3, 4, 5]), NIGHT)[-1]["date"], "2026-01-09")
        with self.assertRaises(ValueError):
            adjusted.parse_bars({**item([1, 2]), "c": [1]}, NIGHT)


if __name__ == "__main__":
    unittest.main()
