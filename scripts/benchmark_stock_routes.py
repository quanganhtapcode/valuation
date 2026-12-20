"""Run with python -m scripts.benchmark_stock_routes. No external requests."""
import sqlite3
import statistics
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from types import SimpleNamespace
from unittest.mock import patch

from flask import Blueprint, Flask

from backend.cache_utils import _global_cache
from backend.data_sources.vci import VCIClient as VCI
from backend.routes.stock import history, prices
from backend.stock_provider import StockDataProvider


def main():
    app = Flask(__name__)
    blueprint = Blueprint("bench", __name__)
    history.register(blueprint)
    prices.register(blueprint)
    app.register_blueprint(blueprint)
    provider = StockDataProvider.__new__(StockDataProvider)
    provider._stock_data_cache = {}
    calls = Counter()
    quote = dict(s="FPT", c=100000, ref=99000, bp1=99900)

    def direct(*args, **kwargs):
        calls["direct"] += 1
        time.sleep(0.05)
        return SimpleNamespace(status_code=200, json=lambda: [quote])

    def group(group):
        calls["group"] += 1
        time.sleep(0.10)
        return {"FPT": quote} if group == "HOSE" else {}

    def measure(url, barrier=None):
        client = app.test_client()
        if barrier:
            barrier.wait()
        start = time.perf_counter()
        response = client.get(url)
        elapsed = (time.perf_counter() - start) * 1000
        assert response.status_code == 200 and response.json["success"]
        if url.startswith("/price"):
            assert response.json["orderbook"]["bid"][0]["price"] == 99900
        else:
            assert response.json["source"] == "vietcap"
        return elapsed

    def report(label, times):
        print(label, len(times), "median/p95 ms", round(statistics.median(times), 3),
              round(sorted(times)[int(len(times) * .95) - 1], 3), dict(calls))
        calls.clear()

    with (patch.object(prices, "get_provider", return_value=provider),
          patch.object(VCI, "ensure_background_refresh", return_value=None),
          patch.object(VCI._session, "get", direct),
          patch.object(VCI, "_fetch_group_prices", group),
          ThreadPoolExecutor(10) as pool):
        times = []
        for _ in range(10):
            provider._price_cache = {}
            VCI._price_cache = {}
            _global_cache.delete("vci-direct:FPT")
            barrier = Barrier(10)
            times.extend(pool.map(lambda _: measure("/price/FPT", barrier), range(10)))
        report("cold x10", times)
        report("warm", [measure("/price/FPT") for _ in range(200)])

    db = history.db_file("prices", )
    with sqlite3.connect(f"file:{db}?mode=ro", uri=True) as conn:
        conn.row_factory = sqlite3.Row
        for period, count in [("1M", 25), ("1Y", 260), ("ALL", 2520)]:
            rows = [dict(row) for row in conn.execute(
                "SELECT time AS date, open, high, low, close, volume FROM stock_price_history "
                "WHERE symbol='FPT' ORDER BY time DESC LIMIT ?", (count,))][::-1]
            assert rows
            url = f"/stock/history/FPT?period={period}&snapshot=1&format=columns"
            with (patch.object(history, "cache_get_ns", lambda ns, key: rows if ns == "vietcapHistory" else None),
                  patch.object(history, "_history_is_behind", return_value=False)):
                measure(url)
                report(period, [measure(url) for _ in range(100)])


if __name__ == "__main__":
    main()
