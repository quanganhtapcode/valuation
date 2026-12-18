import datetime as dt
import unittest
from unittest.mock import patch

from backend.services.vci_news_sqlite import news_freshness_minutes
from backend.updater.batch_news import RequestPacer, TABS, pending_batch


class NewsPacingTests(unittest.TestCase):
    def test_rotate_before_filtering(self):
        cursor = ("AAA", list(TABS)[-1])
        tasks, deferred = pending_batch(["AAA", "BBB"], {cursor}, cursor, 2)
        self.assertEqual(tasks, [("BBB", t) for t in list(TABS)[:2]])
        self.assertEqual(deferred, 2 * len(TABS) - 3)

    @patch("backend.updater.batch_news.time.monotonic", return_value=100)
    def test_retry_after_and_deadline(self, clock):
        pacer = RequestPacer(4, 120)
        self.assertTrue(pacer.wait())
        pacer.slow_down("30")
        self.assertFalse(pacer.wait())
        self.assertEqual(pacer.interval, 8)
        for _ in range(30):
            pacer.success()
        self.assertEqual(pacer.interval, 4)

    def test_health_window_vietnam(self):
        for hour, minute, expected in [(2, 9, 65), (2, 10, 15), (9, 9, 15), (9, 10, 65)]:
            now = dt.datetime(2026, 12, 18, hour, minute, tzinfo=dt.timezone.utc)
            self.assertEqual(news_freshness_minutes(now), expected)
