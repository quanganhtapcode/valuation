"""World markets, currencies, commodities and crypto from Yahoo.

Yahoo's own WebSocket brings prices as they change. Every 15 seconds the prices it has not sent lately are
asked for one by one, so the page keeps working without it. Each change goes on to the browsers' queues. Forex Factory's stream was the source until December 2026, when that site closed it
to automated access.
"""
from __future__ import annotations

import base64
import json
import logging
import queue
import struct
import threading
import time
from concurrent.futures import ThreadPoolExecutor

import requests
import websocket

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
STREAM_URL = "wss://streamer.finance.yahoo.com/?version=2"
STREAM_QUIET = 60  # seconds without a word before connecting again; crypto never rests
FRESH_SECONDS = 60  # a price the stream sent this recently needs no asking
ASK_ALL_SECONDS = 5 * 60  # yesterday's close comes only with the answers, not with the stream

# Kept open between refreshes: a new connection each time can hang for seconds on its way to Yahoo.
CONNECTIONS = 6
_session = requests.Session()
_session.mount("https://", requests.adapters.HTTPAdapter(pool_connections=1, pool_maxsize=CONNECTIONS))
_session.headers.update(HEADERS)

CHANNELS = {symbol: channel for channel, symbol in SYMBOLS.items()}

_prices: dict[str, dict[str, float]] = {}
_times: dict[str, float] = {}  # when each price was made, by Yahoo's clock
_streamed: dict[str, float] = {}  # when the stream last sent each price, by ours
_clients: set[queue.Queue] = set()
_lock = threading.Lock()
_started = False


def _fetch(symbol: str) -> tuple[float, float, float] | None:
    """(price, previous close, time of the price)"""
    try:
        response = _session.get(URL.format(symbol), timeout=7)
        response.raise_for_status()
        meta = response.json()["chart"]["result"][0]["meta"]
        price = float(meta.get("regularMarketPrice") or 0)
        previous = float(meta.get("chartPreviousClose") or meta.get("previousClose") or 0)
        made = float(meta.get("regularMarketTime") or 0)
    except (requests.RequestException, ValueError, KeyError, IndexError, TypeError):
        return None
    return (price, previous, made) if price > 0 and previous > 0 else None


def _keep(channel: str, price: float, made: float, previous: float | None = None) -> None:
    """Store a price unless a newer one is known, and tell the browsers if anything changed."""
    with _lock:
        known = _prices.get(channel)
        # Of the same moment too: the stream rounds more, and the two would take turns.
        if known and made <= _times[channel]:
            price = known["price"]
        else:
            _times[channel] = made
        previous = previous or (known and known["dayOpen"])
        if not previous:
            return  # the first answer will bring it
        latest = {"price": price, "dayOpen": previous, "changePercent": (price - previous) / previous * 100}
        if latest == known:
            return
        _prices[channel] = latest
        clients = list(_clients)
    for client in clients:
        try:
            client.put_nowait({"channel": channel, **latest})
        except queue.Full:  # a browser that stopped reading
            pass


def refresh(channels) -> int:
    """Ask for these prices once and return how many were answered."""
    answered = 0
    with ThreadPoolExecutor(max_workers=CONNECTIONS) as pool:
        for channel, answer in zip(channels, pool.map(_fetch, [SYMBOLS[channel] for channel in channels])):
            if answer:
                price, previous, made = answer
                _keep(channel, price, made, previous)
                answered += 1
    return answered


def _quiet_channels() -> list[str]:
    """What the stream has not sent lately: closed markets, or everything while it is down."""
    now = time.monotonic()
    return [channel for channel in SYMBOLS if now - _streamed.get(channel, float("-inf")) > FRESH_SECONDS]


def _decode(message: bytes) -> dict[int, bytes | int | float]:
    """The fields of a protobuf message by number; Yahoo sends prices this way."""
    fields, place = {}, 0

    def number() -> int:
        nonlocal place
        value = shift = 0
        while True:
            byte = message[place]
            place += 1
            value |= (byte & 127) << shift
            shift += 7
            if byte < 128:
                return value

    while place < len(message):
        key = number()
        kind = key & 7
        if kind == 0:
            fields[key >> 3] = number()
            continue
        size = {1: 8, 2: None, 5: 4}[kind]
        if size is None:
            size = number()
        part = message[place:place + size]
        place += size
        fields[key >> 3] = part if kind == 2 else struct.unpack("<d" if kind == 1 else "<f", part)[0]
    return fields


def _receive(text: str) -> bool:
    """Keep the price in one message of the stream; False when there is none."""
    try:
        message = json.loads(text)
        if message.get("type") != "pricing":
            return False
        fields = _decode(base64.b64decode(message["message"]))
        channel = CHANNELS[fields[1].decode()]
        price = float(f"{fields[2]:.7g}")  # sent with seven digits; the rest is noise
        made = (fields[3] >> 1) / 1000  # the lowest bit is the sign
    except (ValueError, KeyError, IndexError, TypeError, AttributeError, struct.error):
        return False
    if price <= 0:
        return False
    _keep(channel, price, made)
    # A closed market's last price arrives on joining and says nothing about the stream being live.
    if time.time() - made < FRESH_SECONDS:
        _streamed[channel] = time.monotonic()
    return True


def _listen(on_price) -> None:
    """Follow the stream until it fails or falls silent."""
    connection = websocket.create_connection(STREAM_URL, timeout=REFRESH_SECONDS)
    try:
        joined, heard = float("-inf"), time.monotonic()
        while time.monotonic() - heard < STREAM_QUIET:
            # Yahoo forgets a listener that does not repeat its list.
            if time.monotonic() - joined >= REFRESH_SECONDS:
                connection.send(json.dumps({"subscribe": list(SYMBOLS.values())}))
                joined = time.monotonic()
            try:
                text = connection.recv()
            except websocket.WebSocketTimeoutException:
                continue
            if _receive(text):
                heard = time.monotonic()
                on_price()
    finally:
        connection.close()


def _run_stream() -> None:
    wait, working = REFRESH_SECONDS, None

    def on_price() -> None:
        nonlocal wait, working
        wait = REFRESH_SECONDS
        if not working:
            working = True
            logger.info("World prices: Yahoo stream is live")

    while True:
        problem = "it fell silent"
        try:
            _listen(on_price)
        except Exception as error:
            problem = f"{type(error).__name__}: {str(error)[:120]}"
        if working is not False:
            working = False
            logger.warning("World prices: no Yahoo stream (%s); asking every %d seconds", problem, REFRESH_SECONDS)
        time.sleep(wait)
        wait = min(wait * 2, SLOWEST_SECONDS)


def _run() -> None:
    wait, working, all_asked = REFRESH_SECONDS, None, float("-inf")
    while True:
        ask_all = time.monotonic() - all_asked >= ASK_ALL_SECONDS
        channels = list(SYMBOLS) if ask_all else _quiet_channels()
        try:
            answered = refresh(channels)
        except Exception:
            logger.exception("World prices could not be refreshed")
            answered = 0
        if ask_all and answered:
            all_asked = time.monotonic()
        # One line when it stops and one when it returns, not one for each try.
        if channels and bool(answered) != working:
            working = bool(answered)
            if working:
                logger.info("World prices: %d of %d answered by Yahoo", answered, len(channels))
            else:
                logger.warning("World prices: Yahoo does not answer; the last prices stay")
        wait = REFRESH_SECONDS if answered or not channels else min(wait * 2, SLOWEST_SECONDS)
        time.sleep(wait)


def ensure_started() -> None:
    global _started
    with _lock:
        if _started:
            return
        _started = True
    threading.Thread(target=_run, daemon=True, name="world-prices").start()
    threading.Thread(target=_run_stream, daemon=True, name="world-stream").start()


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
