import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import patch

import requests
from flask import Blueprint, Flask

from backend.routes.stock import technical


class StockTechnicalTests(unittest.TestCase):
    def setUp(self):
        app = Flask(__name__)
        bp = Blueprint("stock", __name__)
        technical.register(bp)
        app.register_blueprint(bp)
        self.client = app.test_client()
        self.now = datetime.now(timezone.utc)
        self.day = self.now.astimezone(technical.MARKET_TZ).date().isoformat()
        self.daily = {"success": True, "data": {"source": "daily_ohlc", "sessionDate": self.day,
                                                "pivot": {"pivotPoint": 60700}}}
        self.local = self.enterContext(patch.object(technical, "query_technical_snapshot", return_value=self.daily))
        self.get = self.enterContext(patch.object(technical.requests, "get"))
        cache = {}
        self.enterContext(patch.object(technical, "cache_get_ns", lambda ns, key: cache.get(key)))
        self.enterContext(patch.object(technical, "cache_set_ns",
                                       lambda ns, key, value, ttl: cache.update({key: value})))
        self.raw = {"successful": True, "serverDateTime": self.now.isoformat(),
                    "data": {"timeFrame": "ONE_DAY", "matchTime": str(int(self.now.timestamp() * 1000)),
                             "price": 61100, "pivot": {"pivotPoint": 61367},
                             "movingAverages": [{"name": "sma20"}], "oscillators": [{"name": "rsi"}]}}
        self.get.return_value.json.return_value = self.raw

    def test_live_signals_preserve_daily_pivots_and_cache(self):
        for _ in range(2):
            data = self.client.get("/stock/MSN/technical?compact=1").json["data"]
            self.assertEqual(data["pivot"]["pivotPoint"], 60700)
            self.assertEqual(data["price"], 61100)
            self.assertEqual(data["oscillators"][0]["name"], "rsi")
        self.get.assert_called_once()

    def test_timeout_keeps_daily_data_and_short_caches_failure(self):
        self.get.side_effect = requests.Timeout()
        for _ in range(2):
            self.assertEqual(self.client.get("/stock/MSN/technical").json, self.daily)
        self.get.assert_called_once()

    def test_live_signals_replace_stored_ones_which_remain_the_fallback(self):
        stored = {"success": True, "data": {"price": 60000, "sessionDate": self.day, "pivot": {"pivotPoint": 60700},
                                            "movingAverages": [{"name": "sma20"}]}}
        self.local.return_value = stored
        data = self.client.get("/stock/MSN/technical").json["data"]
        self.assertEqual((data["price"], data["pivot"]["pivotPoint"]), (61100, 60700))
        self.get.side_effect = requests.Timeout()
        self.assertEqual(self.client.get("/stock/VNM/technical").json, stored)

    def test_stale_trade_does_not_replace_daily_data(self):
        self.raw["data"]["matchTime"] = int((self.now - timedelta(days=10)).timestamp() * 1000)
        self.assertEqual(self.client.get("/stock/MSN/technical").json, self.daily)

    def test_hourly_response_cannot_be_used_as_weekly(self):
        self.local.return_value = None
        self.raw["data"]["timeFrame"] = "ONE_HOUR"
        self.assertEqual(self.client.get("/stock/MSN/technical/1h").status_code, 200)
        self.assertEqual(self.client.get("/stock/MSN/technical/1w").status_code, 404)
