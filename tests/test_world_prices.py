import unittest
from unittest.mock import MagicMock, patch

from backend.data_sources import world_prices


def answer(price, previous=100, status=200):
    response = MagicMock(status_code=status)
    response.json.return_value = {"chart": {"result": [{"meta": {"regularMarketPrice": price, "chartPreviousClose": previous}}]}}
    return response


class WorldPriceTests(unittest.TestCase):
    def setUp(self):
        for name, value in {"_prices": {}, "_clients": set(), "SYMBOLS": {"SPX/USD": "^GSPC"}}.items():
            patcher = patch.object(world_prices, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)

    def refresh(self, response):
        with patch.object(world_prices._session, "get", side_effect=[response]):
            return world_prices.refresh()

    def test_browsers_get_each_change_once(self):
        browser = world_prices.register_client()
        self.assertEqual([self.refresh(answer(102)), self.refresh(answer(102)), self.refresh(answer(99))], [1, 1, 1])
        self.assertEqual(browser.qsize(), 2)
        self.assertEqual(browser.get(), {"channel": "SPX/USD", "price": 102, "dayOpen": 100, "changePercent": 2})
        world_prices.unregister_client(browser)
        self.refresh(answer(98))
        self.assertEqual(browser.qsize(), 1)

    def test_the_last_price_stays_when_yahoo_fails(self):
        self.refresh(answer(102))
        broken = MagicMock()
        broken.json.return_value = {"chart": {"result": None}}
        for response in (world_prices.requests.ConnectionError(), broken, answer(0)):
            self.assertEqual(self.refresh(response), 0)
        self.assertEqual(world_prices.get_prices()["SPX/USD"]["price"], 102)


if __name__ == "__main__":
    unittest.main()
