import sqlite3
import tempfile
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from pathlib import Path
from threading import Barrier
from types import SimpleNamespace
from unittest.mock import patch

from flask import Blueprint, Flask

from backend.cache import _global_cache
from backend.data_sources.vci import VCIClient as VCI
from backend.routes.stock import history


class StockLoadingTests(unittest.TestCase):
    def setUp(self):
        for field in ("_price_cache", "_last_bulk_attempt", "_prices_source", "_last_cache_update", "_prices_ws_last_update"):
            self.addCleanup(setattr, VCI, field, getattr(VCI, field))
        VCI._price_cache = {}
        _global_cache.delete("vci-direct:FPT")
        self.addCleanup(_global_cache.delete, "vci-direct:FPT")

    def test_bulk_preserves_failed_exchange_and_new_ticks(self):
        VCI._price_cache = {"ABC": {"c": 10}, "FPT": {"c": 11}}

        def fetch(group):
            if group == "HOSE":
                VCI._apply_price_updates({"FPT": {"c": 13}}, "SOCKET_IO")
                return {"FPT": {"c": 12, "ref": 10}, "VCB": {"c": 20}}
            return {}

        with patch.object(VCI, "_fetch_group_prices", fetch):
            VCI.update_bulk_cache()
        self.assertEqual(VCI._price_cache, {
            "ABC": {"c": 10}, "FPT": {"c": 13, "ref": 10}, "VCB": {"c": 20},
        })

    def test_untraded_stock_gets_the_new_reference_while_socket_is_busy(self):
        VCI._prices_ws_last_update = time.time()
        VCI._last_bulk_attempt = time.monotonic()
        self.assertFalse(VCI._bulk_refresh_due())
        VCI._last_bulk_attempt -= VCI._BULK_REFRESH_SECONDS
        self.assertTrue(VCI._bulk_refresh_due())

        VCI._price_cache = {"BAB": {"s": "BAB", "c": 16500, "ref": 15000}, "FPT": {"s": "FPT", "c": 11, "ref": 10}}

        def fetch(group):
            if group != "HNX":
                return {}
            VCI._apply_price_updates({"FPT": {"c": 13}}, "SOCKET_IO")
            return {"BAB": {"s": "BAB", "c": 0, "ref": 16500}, "FPT": {"s": "FPT", "c": 12, "ref": 12}}

        with patch.object(VCI, "_fetch_group_prices", fetch), patch.object(VCI, "ensure_background_refresh"):
            VCI.update_bulk_cache()
            self.assertEqual(VCI.get_price_detail("BAB")["price"], 16500)
            self.assertEqual(VCI.get_price_detail("BAB")["ref_price"], 16500)
        self.assertEqual((VCI._price_cache["FPT"]["c"], VCI._price_cache["FPT"]["ref"]), (13, 12))

    def test_concurrent_refresh(self):
        barrier = Barrier(6)

        def refresh(_):
            barrier.wait()
            VCI.update_bulk_cache()

        with patch.object(VCI, "_fetch_group_prices", side_effect=lambda _: time.sleep(.05) or {}) as fetch:
            with ThreadPoolExecutor(6) as pool:
                list(pool.map(refresh, range(6)))
            self.assertEqual(fetch.call_count, 3)

    def test_negative_cache_yields_to_stream(self):
        with (patch.object(VCI, "ensure_background_refresh"),
              patch.object(VCI._session, "get", return_value=SimpleNamespace(status_code=404)) as get):
            self.assertIsNone(VCI.get_price("FPT"))
            self.assertIsNone(VCI.get_price("FPT"))
            VCI._apply_price_updates({"FPT": {"c": 15}}, "SOCKET_IO")
            self.assertEqual(VCI.get_price("FPT"), 15)
            get.assert_called_once()

    def test_history_prefers_adjusted_until_new_db_session(self):
        app = Flask(__name__)
        bp = Blueprint("test", __name__)
        history.register(bp)
        app.register_blueprint(bp)
        yesterday = (date.today() - timedelta(days=1)).isoformat()
        rows = [dict(date=yesterday, open=1, close=1, high=1, low=1, volume=1)]
        with (tempfile.TemporaryDirectory() as tmp,
              patch.object(history, "db_file", return_value=Path(tmp) / "prices.db"),
              patch.object(history, "cache_get_ns", lambda ns, key: {"vietcapHistory": rows, "etfs": []}.get(ns, True)),
              patch.object(history, "_history_is_behind", return_value=False)):
            conn = sqlite3.connect(history.db_file("prices", ))
            try:
                conn.execute("CREATE TABLE stock_price_history(symbol, time, open, high, low, close, volume)")
                for day, source in [(yesterday, "vietcap"), (date.today().isoformat(), "sqlite")]:
                    conn.execute("INSERT INTO stock_price_history VALUES ('FPT', ?, 2,2,2,2,2)", (day,))
                    conn.commit()
                    data = app.test_client().get("/stock/history/FPT?snapshot=1").json
                    self.assertEqual(data["source"], source)
                    self.assertEqual(data["latest_date"], day)
            finally:
                conn.close()

    def test_etf_history_comes_from_the_stored_prices(self):
        app = Flask(__name__)
        bp = Blueprint("test", __name__)
        history.register(bp)
        app.register_blueprint(bp)
        today = date.today().isoformat()
        with (tempfile.TemporaryDirectory() as tmp,
              patch.object(history, "db_file", return_value=Path(tmp) / "prices.db"),
              patch.object(history, "cache_get_ns", return_value=None),
              patch.object(history, "cache_set_ns"),
              patch.object(history, "etf_symbols", return_value=["E1VFVN30"]),
              patch.object(history, "_fetch_gap_chart") as upstream):
            conn = sqlite3.connect(history.db_file("prices"))
            conn.execute("CREATE TABLE stock_price_history(symbol, time, open, high, low, close, volume)")
            conn.execute("INSERT INTO stock_price_history VALUES ('E1VFVN30', ?, 2,2,2,2,0)", (today,))
            conn.commit()
            conn.close()
            for path in ("/stock/history/E1VFVN30?snapshot=1", "/stock/history/E1VFVN30", "/history/E1VFVN30"):
                data = app.test_client().get(path).json["data"]
                self.assertEqual([(row["date"], row["close"]) for row in data], [(today, 2)])
            upstream.assert_not_called()

    def test_chart_misses_share_one_fetch(self):
        app = Flask(__name__)
        bp = Blueprint("test", __name__)
        history.register(bp)
        app.register_blueprint(bp)
        barrier = Barrier(6)

        def request_chart(_):
            client = app.test_client()
            barrier.wait()
            return client.get("/stock/history/FPT").status_code

        def fetch(*args, **kwargs):
            time.sleep(.06)
            return [dict(t=[time.time()], o=[1], h=[1], l=[1], c=[1], v=[1])]

        with (tempfile.TemporaryDirectory() as tmp,
              patch.object(history, "_HISTORY_CACHE_DIR", Path(tmp)),
              patch.object(history, "db_file", return_value=Path(tmp) / "empty.sqlite"),
              patch.object(history, "cache_get_ns", return_value=None),
              patch.object(history, "cache_set_ns"),
              patch.object(history, "_history_is_behind", return_value=False),
              patch.object(history, "_fetch_gap_chart", side_effect=fetch) as upstream,
              ThreadPoolExecutor(6) as pool):
            conn = sqlite3.connect(history.db_file("prices", ))
            conn.execute("CREATE TABLE stock_price_history(symbol, time, open, high, low, close, volume)")
            conn.close()
            self.assertEqual(list(pool.map(request_chart, range(6))), [200] * 6)
            upstream.assert_called_once()
