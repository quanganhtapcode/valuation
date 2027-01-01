import unittest
from datetime import datetime
from unittest.mock import patch

from automation import bot_menu
from automation.earnings_alert import TELEGRAM_SAFE_LENGTH

NOW = datetime(2026, 12, 27, 20)
IPV6 = "2402:800:6e1a:3ba9:a818:9a5a:6b43:fb9a"


def row(ip=IPV6, items="FPT", at="2026-12-26 14:05:09", years="2017-2025"):
    return {"ip": ip, "country": "VN", "kind": "financials", "items": items, "format": "xlsx", "years": years,
            "query": "scope=ticker", "at": at}


def presses(keyboard):
    return [item["callback_data"] for line in keyboard for item in line]


class BotMenuTests(unittest.TestCase):
    def open(self, data, rows):
        with patch.object(bot_menu, "load", return_value=rows):
            return bot_menu.screen(data)

    def test_address_button_opens_its_files(self):
        rows = [row(), row("1.2.3.4", "VCB")]
        _, keyboard = self.open("who:7", rows)
        press = next(data for data in presses(keyboard) if data.startswith("ip:") and IPV6 in data)
        text, keyboard = self.open(press, rows)
        self.assertIn("14:05 26/12: FPT", text)
        self.assertNotIn("VCB", text)
        self.assertIn(f"ip:30:0:{IPV6}", presses(keyboard))

    def test_every_button_works_and_fits_telegram(self):
        rows = [row(IPV6[:-2] + f"{n:02}", "&" * 200, years="<" * 500) for n in range(40) for _ in range(3)]
        todo, seen = ["home"], set()
        while todo:
            data = todo.pop()
            if data in seen or data in {"status", "send_token"}:
                continue
            seen.add(data)
            text, keyboard = self.open(data, rows)
            self.assertLessEqual(len(text), TELEGRAM_SAFE_LENGTH + 10)
            self.assertTrue(all(len(press.encode()) <= 64 for press in presses(keyboard)))
            todo += presses(keyboard)
        self.assertIn("who:7:4:", seen)

    def test_latest_first_and_empty_periods(self):
        text, _ = self.open("new:7", [row(at="2026-12-21 09:00:00"), row(items="VCB")])
        self.assertLess(text.index("VCB"), text.index("FPT"))
        for view in ("sum", "new", "who", "ip"):
            self.assertTrue(self.open(f"{view}:1", [])[0])

    def test_unknown_button_is_ignored(self):
        for data in ("", "send_token", "sum:999", "sum:x", "bad:7"):
            self.assertIsNone(self.open(data, []))


if __name__ == "__main__":
    unittest.main()
