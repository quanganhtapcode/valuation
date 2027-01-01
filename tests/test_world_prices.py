import base64
import json
import struct
import time
import unittest
from unittest.mock import MagicMock, patch

from backend.data_sources import world_prices


def answer(price, previous=100, made=1000):
    response = MagicMock()
    response.json.return_value = {"chart": {"result": [{"meta": {
        "regularMarketPrice": price, "chartPreviousClose": previous, "regularMarketTime": made}}]}}
    return response


def number(value):
    parts = bytearray()
    while value > 127:
        parts.append(value & 127 | 128)
        value >>= 7
    return bytes([*parts, value])


def pricing(symbol, price, made):
    """A message as Yahoo's stream sends it, with a field we do not use at the end."""
    body = (b"\x0a" + number(len(symbol)) + symbol.encode() + b"\x15" + struct.pack("<f", price)
            + b"\x18" + number(int(made * 1000) << 1) + b"\x22\x03USD")
    return json.dumps({"type": "pricing", "message": base64.b64encode(body).decode()})


class WorldPriceTests(unittest.TestCase):
    def setUp(self):
        for name, value in {"_prices": {}, "_times": {}, "_streamed": {}, "_clients": set(),
                            "SYMBOLS": {"EUR/USD": "EURUSD=X"}, "CHANNELS": {"EURUSD=X": "EUR/USD"}}.items():
            patcher = patch.object(world_prices, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)

    def refresh(self, response):
        with patch.object(world_prices._session, "get", side_effect=[response]):
            return world_prices.refresh(["EUR/USD"])

    def price(self):
        return world_prices.get_prices()["EUR/USD"]["price"]

    def test_browsers_get_each_change_once(self):
        browser = world_prices.register_client()
        self.assertEqual([self.refresh(answer(102)), self.refresh(answer(102, made=1001)), self.refresh(answer(99, made=1002))], [1, 1, 1])
        self.assertEqual(browser.qsize(), 2)
        self.assertEqual(browser.get(), {"channel": "EUR/USD", "price": 102, "dayOpen": 100, "changePercent": 2})
        world_prices.unregister_client(browser)
        self.refresh(answer(98, made=1003))
        self.assertEqual(browser.qsize(), 1)

    def test_the_last_price_stays_when_yahoo_fails(self):
        self.refresh(answer(102))
        broken = MagicMock()
        broken.json.return_value = {"chart": {"result": None}}
        for response in (world_prices.requests.ConnectionError(), broken, answer(0)):
            self.assertEqual(self.refresh(response), 0)
        self.assertEqual(self.price(), 102)

    def test_the_stream_sends_prices_and_an_older_answer_does_not_undo_them(self):
        now = time.time()
        self.assertTrue(world_prices._receive(pricing("EURUSD=X", 1.0552, now)))
        self.assertEqual(world_prices.get_prices(), {})  # no previous close to compare with yet
        self.refresh(answer(1.05, 1, now - 30))
        self.refresh(answer(1.05, 1, now - 30))
        world_prices._receive(pricing("EURUSD=X", 1.0552, now + 1))
        self.assertEqual(world_prices.get_prices()["EUR/USD"]["price"], 1.0552)
        self.refresh(answer(1.05, 1.1, now - 30))
        self.assertEqual((self.price(), world_prices.get_prices()["EUR/USD"]["dayOpen"]), (1.0552, 1.1))
        self.refresh(answer(1.06, 1.1, now + 5))
        self.assertEqual(self.price(), 1.06)

    def test_rounding_does_not_look_like_a_change(self):
        browser = world_prices.register_client()
        self.refresh(answer(27264.361))
        world_prices._receive(pricing("EURUSD=X", 27264.361, 1000))
        self.refresh(answer(27264.361))
        self.assertEqual((browser.qsize(), self.price()), (1, 27264.361))

    def test_only_prices_the_stream_leaves_out_are_asked_for(self):
        self.refresh(answer(1.05, 1, 1000))
        world_prices._receive(pricing("EURUSD=X", 1.05, time.time() - 3600))  # a closed market
        self.assertEqual(world_prices._quiet_channels(), ["EUR/USD"])
        world_prices._receive(pricing("EURUSD=X", 1.06, time.time()))
        self.assertEqual(world_prices._quiet_channels(), [])
        world_prices._streamed["EUR/USD"] -= world_prices.FRESH_SECONDS + 1  # the stream went away
        self.assertEqual(world_prices._quiet_channels(), ["EUR/USD"])

    def test_unknown_messages_are_ignored(self):
        for text in ("", "[]", "{}", '{"type": "pricing", "message": "AAAA"}', '{"type": "pricing", "message": "Cv8="}',
                     pricing("NOPE", 1, 1000), pricing("EURUSD=X", 0, 1000)):
            self.assertFalse(world_prices._receive(text), text)


if __name__ == "__main__":
    unittest.main()
