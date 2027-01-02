import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from flask import Blueprint, Flask

from backend.routes.market import macro
from backend.services.macro_page import FOLDERS, SECTIONS
from backend.services.macro_page_cn import NAMES, UNITS
from backend.services.macro_series import ENDED, SERIES


class VietnamReportTest(unittest.TestCase):
    def test_page_layout(self):
        for section, codes in SECTIONS.items():
            self.assertEqual(len(codes), len(set(codes)), section)
            self.assertLessEqual(len(codes), 40 if section == 'overview' else 20, section)
            for code in codes:
                self.assertIn(code, SERIES)
                self.assertNotIn(code, ENDED)
        # Every series on the page has a Chinese name and unit, and no two share a name.
        shown = {code for codes in SECTIONS.values() for code in codes}
        self.assertEqual(shown, set(NAMES))
        self.assertEqual(len(shown), len(set(NAMES.values())))
        self.assertLessEqual({SERIES[code].unit[1] for code in shown}, set(UNITS))
        self.assertEqual(sum(map(len, FOLDERS.values())) + 1, len(SECTIONS))

    def test_same_observations_across_groups_and_overview(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'macro.sqlite'
            db = sqlite3.connect(path)
            db.executescript("""
                CREATE TABLE macro_catalog (
                    symbol, group_id, frequency, name_vi, name_en, unit_vi, unit_en, status
                );
                CREATE TABLE macro_series (symbol, date, value, source);
                INSERT INTO macro_catalog VALUES
                    ('VN_GDP_YOY_Q','growth','Q','GDP','GDP','%','%','active'),
                    ('VN_INTERBANK_ON_D','rates','D','Qua đêm','Overnight','%','%','active'),
                    ('FX_USDVND_CENTRAL_D','fx','D','Trung tâm','Central','VND','VND','ended'),
                    ('VN_OMO_REPO_7D_RATE_D','omo','D','OMO 7 ngày','OMO 7 days','%','%','active'),
                    ('FX_EURUSD_D','fx-world','D','EUR/USD','EUR/USD','USD','USD','active');
                INSERT INTO macro_series VALUES
                    ('VN_GDP_YOY_Q','2024-03-31',0,'internal'),
                    ('VN_GDP_YOY_Q','2024-09-30',5,'internal'),
                    ('VN_INTERBANK_ON_D','2024-03-15',1,'internal'),
                    ('FX_USDVND_CENTRAL_D','2024-03-15',24000,'internal'),
                    ('FX_EURUSD_D','2024-03-15',1.1,'internal');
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
                self.assertEqual([item['code'] for item in fx], ['FX_USDVND_CENTRAL_D'])
                self.assertTrue(fx[0]['ended'])
                # Groups of the catalog that the page leaves out.
                self.assertEqual(client.get('/macro/report?group=omo').status_code, 400)
                # Old codes of the same series still answer.
                for symbol in ('VN_GDP_YOY', 'VN_GDP_YOY_Q'):
                    self.assertEqual(client.get(f'/macro/history?symbol={symbol}').get_json(),
                                     [{'date': '2024-03-31', 'close': 0}, {'date': '2024-09-30', 'close': 5}])
                self.assertEqual(client.get('/macro/history/batch?symbols=VN_GDP_YOY_Q,NONE').status_code, 400)
                self.assertEqual(client.get('/macro/report?group=fx-world').status_code, 400)
                self.assertNotIn('internal', str(overview))
                self.assertFalse(growth[0]['ended'])
                self.assertEqual(client.get('/macro/report?group=unknown').status_code, 400)
