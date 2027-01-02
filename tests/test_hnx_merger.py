import datetime as dt
import sqlite3
import unittest
from unittest.mock import patch

from backend import security_master
from backend.market_standard import exchange_code
from backend.routes import market_exports
from scripts.fetch import vci_index_history, vci_screener


class HnxMergerTest(unittest.TestCase):
    def test_effective_date(self):
        self.assertFalse(security_master.hnx_merged(dt.date(2026, 12, 27)))
        self.assertTrue(security_master.hnx_merged(dt.date(2026, 12, 28)))

    def test_exchange_code_follows_the_move(self):
        for merged, expected in ((False, "HNX"), (True, "HOSE")):
            with patch.object(security_master, "hnx_merged", return_value=merged):
                self.assertEqual(exchange_code("HNX"), expected)
                self.assertEqual(exchange_code("UPCOM"), "UPCOM")

    def test_screener_remaps_only_after_the_move(self):
        items = [{"ticker": "SHS", "exchange": "HNX"}, {"ticker": "BSR", "exchange": "UPCOM"}]
        for merged, expected in ((False, "HNX"), (True, "HSX")):
            with patch.object(vci_screener, "hnx_merged", return_value=merged):
                conn = sqlite3.connect(":memory:")
                vci_screener.ensure_schema(conn)
                vci_screener.upsert_items(conn, items, "2026-12-28T00:00:00Z")
                rows = dict(conn.execute("SELECT ticker, exchange FROM screening_data"))
                self.assertEqual(rows, {"SHS": expected, "BSR": "UPCOM"})
                conn.close()

    def test_directory_remembers_the_last_hnx_list(self):
        self.assertEqual(len(market_exports.HNX_LAST), 299)
        conn = sqlite3.connect(":memory:")
        conn.execute("CREATE TABLE t (ticker)")
        conn.executemany("INSERT INTO t VALUES (?)", [("SHS",), ("FPT",)])
        columns = market_exports.standard_columns(market_exports.DATASETS["companies"])
        self.assertEqual(list(columns)[3:6], ["exchange", "board", "former_exchange"])
        self.assertEqual(dict(conn.execute(f"SELECT ticker, {columns['former_exchange']} FROM t")), {"SHS": "HNX", "FPT": None})
        conn.close()

    def test_discontinued_index_does_not_block_the_others(self):
        argv = ["x", "--incremental", "--indexes", "VNINDEX,HNXIndex,VN30", "--db", "unused"]
        with patch("sys.argv", argv), patch.object(vci_index_history, "hnx_merged", return_value=True), \
                patch.object(vci_index_history, "fetch_pages_to_sqlite") as fetch:
            vci_index_history.main()
        self.assertEqual([call.kwargs["index_code"] for call in fetch.call_args_list], ["VNINDEX", "VN30"])


if __name__ == "__main__":
    unittest.main()
