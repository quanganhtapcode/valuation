"""Store the adjusted OHLCV series that the stock chart shows.

A split or dividend rescales every earlier price, so a symbol is fetched again
in full as soon as its recent sessions no longer match the stored ones. The
file has the same table as the unadjusted history and must never be mixed with it.
"""

import json
import math
import random
import time
from datetime import datetime, timedelta, timezone

from backend.db import read_connection
from backend.routes.stock.history import _fetch_gap_chart
from backend.updater.price_history import PriceHistoryUpdater, _parse_args, logger

URL = "https://trading.vietcap.com.vn/api/chart/OHLCChart/gap-chart"
HEADERS = {
    "Content-Type": "application/json",
    "Origin": "https://trading.vietcap.com.vn",
    "Referer": "https://trading.vietcap.com.vn/",
    "Accept": "application/json, text/plain, */*",
}
RECENT = 30
ALL = 10_000  # The market has had about 6,400 sessions since it opened in 2000.
PRICES = ("open", "high", "low", "close")


def parse_bars(item: dict, now: datetime | None = None) -> list[dict]:
    """Finished daily sessions, oldest first."""
    columns = [item.get(key) or [] for key in "tohlcv"]
    if len({len(column) for column in columns}) != 1:
        raise ValueError("Chart columns have different lengths")
    now = (now or datetime.now(timezone.utc)).astimezone(timezone(timedelta(hours=7)))
    unfinished = now.strftime("%Y-%m-%d") if now.hour < 16 else "9999"
    bars = {}
    for stamp, *prices, volume in zip(*columns):
        day = datetime.fromtimestamp(float(stamp), timezone.utc).strftime("%Y-%m-%d")
        if day < unfinished:
            bars[day] = {"date": day, **dict(zip(PRICES, prices)), "volume": round(float(volume or 0))}
    return [bars[day] for day in sorted(bars)]


def same_scale(stored: dict[str, tuple], bars: list[dict]) -> bool:
    """True when the sessions in both have equal prices, and there is at least one."""
    shared = [(stored[bar["date"]], bar) for bar in bars if bar["date"] in stored]
    return bool(shared) and all(
        math.isclose(old or 0, float(bar[key] or 0), rel_tol=1e-6)
        for row, bar in shared for old, key in zip(row, PRICES))


class AdjustedPriceUpdater(PriceHistoryUpdater):
    database = "adjusted_prices"
    include_etfs = False  # The source never adjusts ETF prices.

    def fetch(self, symbol: str, count: int) -> list[dict]:
        body = json.dumps({"symbols": [symbol], "timeFrame": "ONE_DAY",
                           "countBack": count, "to": int(time.time())}).encode()
        for attempt in range(self.retries + 1):
            self._wait_turn()
            try:
                item = _fetch_gap_chart(URL, headers=HEADERS, payload=body)[0]
                if item.get("symbol") != symbol:
                    raise ValueError(f"Received {item.get('symbol')} instead of {symbol}")
                return parse_bars(item)
            except Exception:
                if attempt == self.retries:
                    raise
                time.sleep(self.retry_backoff ** attempt + random.uniform(0, 0.4))
        return []

    def stored(self, symbol: str) -> dict[str, tuple]:
        with read_connection(self.price_db_path) as conn:
            return {row[0]: tuple(row[1:]) for row in conn.execute(
                "SELECT time, open, high, low, close FROM stock_price_history WHERE symbol = ?", (symbol,))}

    def fetch_and_store_symbol(self, symbol: str) -> dict:
        try:
            stored = self.stored(symbol)
            if self.incremental and stored:
                bars = self.fetch(symbol, RECENT)
                if same_scale(stored, bars):
                    new = [bar for bar in bars if bar["date"] >= max(stored)]
                    inserted = self.insert_price_records(symbol, new)
                    return {"symbol": symbol, "success": True, "inserted": inserted, "up_to_date": len(new) < 2}
            bars = self.fetch(symbol, ALL)
            if not bars:
                raise ValueError("No finished sessions returned")
            # A cut-off reply must not replace a longer series.
            if len(bars) < 0.95 * len(stored) or bars[-1]["date"] < max(stored, default=""):
                raise ValueError(f"Only {len(bars)} sessions returned, {len(stored)} stored")
            inserted = self.insert_price_records(symbol, bars, replace=True)
            logger.info("+ %s: %d sessions replaced", symbol, inserted)
            return {"symbol": symbol, "success": True, "inserted": inserted}
        except Exception as exc:
            if "no chart series" in str(exc) and not self.stored(symbol):
                logger.info("- %s: not traded yet", symbol)
                return {"symbol": symbol, "success": True, "inserted": 0, "up_to_date": True}
            logger.error("x %s: %s", symbol, exc)
            return {"symbol": symbol, "success": False, "error": str(exc), "inserted": 0}


def main() -> int:
    args = _parse_args()
    symbols = [s.strip().upper() for s in args.symbols.split(",") if s.strip()] if args.symbols else None
    updater = AdjustedPriceUpdater(max_workers=args.workers, delay=args.delay, incremental=not args.full)
    stats = updater.run(symbols=symbols, test_mode=args.test)
    return 1 if not stats["total"] else (75 if stats["failed"] else 0)


if __name__ == "__main__":
    raise SystemExit(main())
