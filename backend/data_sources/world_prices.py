"""World markets, currencies, commodities and crypto, refreshed from Yahoo every 15 seconds.

A background thread keeps the latest prices in memory and passes each change on to the browsers'
WebSocket queues. Forex Factory's stream was the source until December 2026, when that site closed it
to automated access.
"""
from __future__ import annotations

import logging
import queue
import threading
import time
from concurrent.futures import ThreadPoolExecutor

import requests

logger = logging.getLogger(__name__)

# The website knows each price by its channel name.
SYMBOLS = {
    # Currencies
    "EUR/USD": "EURUSD=X", "GBP/USD": "GBPUSD=X", "USD/JPY": "USDJPY=X", "AUD/USD": "AUDUSD=X",
    "USD/CHF": "USDCHF=X", "USD/CAD": "USDCAD=X", "NZD/USD": "NZDUSD=X",
    # Asia-Pacific indices
    "Nikkei225/USD": "^N225", "KOSPI/USD": "^KS11", "ASX/USD": "^AXJO",
    # European indices
    "DAX/USD": "^GDAXI", "FTSE100/USD": "^FTSE", "CAC/USD": "^FCHI", "STOXX50/USD": "^STOXX50E",
    # US indices, volatility and the dollar index
    "SPX/USD": "^GSPC", "NDX/USD": "^NDX", "Dow/USD": "^DJI", "VIX/USD": "^VIX", "DXY/USD": "DX-Y.NYB", "US2000/USD": "^RUT",
    # Commodities and crypto
    "Gold/USD": "GC=F", "Silver/USD": "SI=F", "WTI/USD": "CL=F", "Brent/USD": "BZ=F", "BTC/USD": "BTC-USD", "ETH/USD": "ETH-USD",
}
URL = "https://query1.finance.yahoo.com/v8/finance/chart/{}?interval=1d&range=1d"
HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept": "application/json",
}
REFRESH_SECONDS = 15
SLOWEST_SECONDS = 5 * 60  # between tries while Yahoo does not answer

# Kept open between refreshes: a new connection each time can hang for seconds on its way to Yahoo.
CONNECTIONS = 6
_session = requests.Session()
_session.mount("https://", requests.adapters.HTTPAdapter(pool_connections=1, pool_maxsize=CONNECTIONS))
_session.headers.update(HEADERS)

_prices: dict[str, dict[str, float]] = {}
_clients: set[queue.Queue] = set()
_lock = threading.Lock()
_started = False


def _fetch(symbol: str) -> dict[str, float] | None:
    try:
        response = _session.get(URL.format(symbol), timeout=7)
        response.raise_for_status()
        meta = response.json()["chart"]["result"][0]["meta"]
        price = float(meta.get("regularMarketPrice") or 0)
        previous = float(meta.get("chartPreviousClose") or meta.get("previousClose") or 0)
    except (requests.RequestException, ValueError, KeyError, IndexError, TypeError):
        return None
    if price <= 0 or previous <= 0:
        return None
    return {"price": price, "dayOpen": previous, "changePercent": (price - previous) / previous * 100}


def refresh() -> int:
    """Fetch every price once, pass on the changed ones and return how many were answered."""
    answered = 0
    with ThreadPoolExecutor(max_workers=CONNECTIONS) as pool:
        for channel, price in zip(SYMBOLS, pool.map(_fetch, SYMBOLS.values())):
            if price is None:
                continue
            answered += 1
            with _lock:
                changed = _prices.get(channel) != price
                _prices[channel] = price
                clients = list(_clients) if changed else []
            for client in clients:
                try:
                    client.put_nowait({"channel": channel, **price})
                except queue.Full:  # a browser that stopped reading
                    pass
    return answered


def _run() -> None:
    wait, working = REFRESH_SECONDS, None
    while True:
        try:
            answered = refresh()
        except Exception:
            logger.exception("World prices could not be refreshed")
            answered = 0
        # One line when it stops and one when it returns, not one for each try.
        if bool(answered) != working:
            working = bool(answered)
            if working:
                logger.info("World prices: %d of %d from Yahoo", answered, len(SYMBOLS))
            else:
                logger.warning("World prices: Yahoo does not answer; the last prices stay")
        wait = REFRESH_SECONDS if working else min(wait * 2, SLOWEST_SECONDS)
        time.sleep(wait)


def ensure_started() -> None:
    global _started
    with _lock:
        if _started:
            return
        _started = True
    threading.Thread(target=_run, daemon=True, name="world-prices").start()


def get_prices() -> dict[str, dict[str, float]]:
    with _lock:
        return dict(_prices)


def register_client() -> queue.Queue:
    client: queue.Queue = queue.Queue(maxsize=200)
    with _lock:
        _clients.add(client)
    return client


def unregister_client(client: queue.Queue) -> None:
    with _lock:
        _clients.discard(client)
