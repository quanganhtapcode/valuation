import json
import sqlite3
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import patch

from backend.services import technicals as technical


class TechnicalPivotTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = str(Path(directory.name) / 'test.sqlite')
        self.conn = sqlite3.connect(self.path)
        self.addCleanup(self.conn.close)
        self.conn.executescript("""
            CREATE TABLE technical_snapshots (ticker, timeframe, raw_json, fetched_at_utc);
            CREATE TABLE stock_price_history (symbol, time, high, low, close);
        """)
        self.now = datetime(2026, 12, 2, 11, tzinfo=technical.MARKET_TZ)
        clock = patch.object(technical, 'datetime', wraps=datetime)
        clock.start().now.return_value = self.now
        self.addCleanup(clock.stop)
        history = patch.object(technical, 'db_file', return_value=self.path)
        history.start()
        self.addCleanup(history.stop)

    def provider(self, frame, age):
        with self.conn:
            self.conn.execute('INSERT INTO technical_snapshots VALUES (?,?,?,?)',
                              ('PNJ', frame, json.dumps({'successful': True, 'data': {'price': 12400, 'pivot': {'support1': 39950}}}),
                               (self.now - age).isoformat()))

    def candle(self, date, high=12500, low=11600, close=12350):
        with self.conn:
            self.conn.execute('INSERT INTO stock_price_history VALUES (?,?,?,?,?)', ('PNJ', date, high, low, close))

    def read(self, frame='ONE_DAY'):
        return technical.query_technical_snapshot(self.path, 'pnj', frame)

    def test_old_rating_is_replaced_with_completed_session_pivots(self):
        self.provider('ONE_DAY', timedelta(days=100))
        self.candle('2026-11-30')
        self.candle('2026-12-02', 90000, 80000, 85000)
        data = self.read()['data']
        self.assertEqual(data['sessionDate'], '2026-11-30')
        self.assertEqual((data['pivot']['support1'], data['pivot']['resistance1']), (11800, 12700))
        self.assertEqual((data['pivot']['support3'], data['pivot']['resistance3']), (10900, 13600))
        self.assertNotIn('gaugeSummary', data)

    def test_fresh_provider_and_other_timeframes(self):
        self.provider('ONE_DAY', timedelta(minutes=30))
        self.provider('ONE_HOUR', timedelta(days=1))
        self.candle('2026-12-01')
        data = self.read()['data']
        self.assertEqual((data['pivot']['support1'], data['sessionDate']), (11800, '2026-12-01'))
        self.assertEqual(data['price'], 12400)
        self.assertIsNone(self.read('ONE_HOUR'))
        self.assertIsNone(self.read('ONE_WEEK'))

    def test_fetch_time_cannot_refresh_a_stale_upstream_payload(self):
        self.provider('ONE_DAY', timedelta(minutes=1))
        raw = json.dumps({'successful': True, 'serverDateTime': '2026-07-21T08:56:00',
                          'data': {'pivot': {'support1': 39950}}})
        with self.conn:
            self.conn.execute('UPDATE technical_snapshots SET raw_json=?', (raw,))
        self.candle('2026-12-01')
        self.assertEqual(self.read()['data']['pivot']['support1'], 11800)

    def test_indicators_of_an_old_candle_are_not_current(self):
        self.provider('ONE_DAY', timedelta(minutes=1))
        matched = int((self.now - timedelta(days=30)).timestamp() * 1000)
        with self.conn:
            self.conn.execute('UPDATE technical_snapshots SET raw_json=?',
                              (json.dumps({'successful': True, 'data': {'price': 1, 'matchTime': str(matched)}}),))
        self.assertIsNone(self.read())

    def test_old_or_invalid_candles_are_unavailable(self):
        self.candle('2026-11-01')
        self.assertIsNone(self.read())
        self.candle('2026-12-01', close=15000)
        self.assertIsNone(self.read())
