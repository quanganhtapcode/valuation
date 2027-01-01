import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

from backend.data_sources.vci import VCIClient
from backend.updater import price_history as updater


class PriceHistoryPageTests(unittest.TestCase):
    def test_empty_page_and_error_are_distinct(self):
        with patch.object(VCIClient._session, "get") as get:
            get.return_value.json.return_value = {"data": {"content": []}}
            self.assertEqual(VCIClient.fetch_price_history_page("FPT"), [])
            get.return_value.json.return_value = {"successful": False, "data": []}
            with self.assertLogs("backend.data_sources.vci", level="ERROR"):
                self.assertIsNone(VCIClient.fetch_price_history_page("FPT"))

    def test_retry_and_pagination_validate_once_per_response(self):
        row = dict(tradingDate="2026-01-05", open=10, high=12, low=9, close=11, volume=100)
        with (tempfile.TemporaryDirectory() as tmp,
              patch.object(updater, "db_file", return_value=str(Path(tmp) / "prices.db")),
              patch.object(VCIClient._session, "get") as get,
              patch.object(VCIClient, "price_history_records", wraps=VCIClient.price_history_records) as parse,
              patch.object(updater.time, "sleep")):
            get.return_value.json.side_effect = [
                {"data": [None]}, {"data": {"content": [row]}}, {"data": []},
            ]
            job = updater.PriceHistoryUpdater(delay=0, recent_page_size=1, retries=1)
            with self.assertLogs("backend.data_sources.vci", level="ERROR"):
                result = job.fetch_and_store_symbol("FPT")
            self.assertTrue(result["success"])
            self.assertEqual(parse.call_count, 3)
            self.assertEqual([c.kwargs["params"]["page"] for c in get.call_args_list], [0, 0, 1])
            self.assertEqual(job.stats["retried_ok"], 1)
            with closing(sqlite3.connect(job.price_db_path)) as conn:
                self.assertEqual(conn.execute("SELECT close FROM stock_price_history").fetchall(), [(11,)])

    def test_only_full_runs_store_unknown_prices_as_null(self):
        row = dict(tradingDate="2018-07-23", openPrice=10, highestPrice=12, lowestPrice=9, closePrice=0, totalVolume=5)
        with (tempfile.TemporaryDirectory() as tmp,
              patch.object(updater, "db_file", return_value=str(Path(tmp) / "prices.db"))):
            daily = updater.PriceHistoryUpdater(incremental=True)
            with self.assertRaises(ValueError):
                daily.insert_price_records("VEA", [row])
            full = updater.PriceHistoryUpdater(incremental=False)
            self.assertEqual(full.insert_price_records("VEA", [row]), 1)
            with self.assertRaises(ValueError):
                full.insert_price_records("VEA", [{**row, "closePrice": -1}])
            full.insert_price_records("FPT", [{**row, "closePrice": 11}])
            full.insert_price_records("FPT", [row])
            self.assertEqual(full.get_latest_date("FPT"), "2018-07-23")
            with closing(sqlite3.connect(full.price_db_path)) as conn:
                self.assertEqual(conn.execute("SELECT close FROM stock_price_history WHERE symbol='FPT'").fetchone(), (11,))
                conn.execute("DELETE FROM stock_price_history WHERE symbol='FPT'")
                conn.commit()
            with closing(sqlite3.connect(full.price_db_path)) as conn:
                self.assertEqual(conn.execute("SELECT open, close, volume FROM stock_price_history").fetchall(),
                                 [(10, None, 5)])
