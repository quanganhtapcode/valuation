import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from flask import Blueprint, Flask

from backend.routes.market import macro


class VietnamReportTest(unittest.TestCase):
    def test_same_observations_across_groups_and_overview(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'macro.sqlite'
            db = sqlite3.connect(path)
            db.executescript("""
                CREATE TABLE macro_catalog (
                    symbol, group_id, frequency, name_vi, name_en, unit_vi, unit_en
                );
                CREATE TABLE macro_series (symbol, date, close, source);
                INSERT INTO macro_catalog VALUES
                    ('VN_GDP_YOY','growth','Q','GDP','GDP','%','%'),
                    ('VN_INTERBANK_ON','rates','D','Qua đêm','Overnight','%','%'),
                    ('USDVND_CENTRAL','fx','D','Trung tâm','Central','VND','VND'),
                    ('EURUSD','fx-world','D','EUR/USD','EUR/USD','USD','USD');
                INSERT INTO macro_series VALUES
                    ('VN_GDP_YOY','2024-03-31',0,'internal'),
                    ('VN_GDP_YOY','2024-09-30',5,'internal'),
                    ('VN_INTERBANK_ON','2024-03-15',1,'internal'),
                    ('USDVND_CENTRAL','2024-03-15',24000,'internal'),
                    ('EURUSD','2024-03-15',1.1,'internal');
            """)
            db.close()
            app = Flask(__name__)
            bp = Blueprint('market', __name__)
            macro.register(bp)
            app.register_blueprint(bp)
            client = app.test_client()
            with patch.object(macro, '_MACRO_HISTORY_DB', path), patch.object(
                macro, 'cache_func', return_value=lambda key, ttl, fn: (fn(), 0)
            ):
                overview = client.get('/macro/report').get_json()['items']
                growth = client.get('/macro/report?group=growth').get_json()['items']
                rates = client.get('/macro/report?group=rates').get_json()['items']
                self.assertCountEqual(overview, growth + rates)
                self.assertEqual(growth[0]['values'], {'2024-03-31': 0, '2024-09-30': 5})
                self.assertEqual(rates[0]['values'], {'2024-03-15': 1})
                fx = client.get('/macro/report?group=fx').get_json()['items']
                self.assertEqual([item['code'] for item in fx], ['USDVND_CENTRAL'])
                self.assertEqual(client.get('/macro/report?group=fx-world').status_code, 400)
                self.assertNotIn('internal', str(overview))
                self.assertFalse(growth[0]['ended'])
                self.assertEqual(client.get('/macro/report?group=unknown').status_code, 400)
