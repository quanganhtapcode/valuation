import sqlite3
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from flask import Blueprint, Flask

from backend.routes.market import macro
from backend.services.macro_monthly import BY_GROUP, SERIES


class MonthlyReportTests(unittest.TestCase):
    def test_catalog(self):
        monthly = {code for code, series in SERIES.items()
                   if code.startswith('VN_') and series.frequency == 'M'}
        self.assertEqual(monthly, {code for group, codes in BY_GROUP.items()
                                  if group != 'overview' for code in codes})
        self.assertTrue(set(BY_GROUP['overview']) <= monthly)

    def test_missing_month_and_zero(self):
        app = Flask(__name__)
        bp = Blueprint('market', __name__)
        macro.register(bp)
        app.register_blueprint(bp)
        client = app.test_client()
        with TemporaryDirectory() as folder:
            path = Path(folder) / 'series.sqlite'
            db = sqlite3.connect(path)
            db.execute('CREATE TABLE macro_series(symbol, date, value, source)')
            db.executemany('INSERT INTO macro_series VALUES (?, ?, ?, ?)', [
                ('VN_CPI_YOY_M', '2024-02-29', 0, 'B'),
                ('VN_CPI_YOY_M', '2023-12-31', -1, 'A'),
                ('VN_GDP_YOY_Q', '2024-03-31', 5, 'C'),
            ])
            db.commit()
            db.close()
            with patch.object(macro, '_MACRO_HISTORY_DB', str(path)), patch.object(
                macro, 'cache_func', return_value=lambda key, ttl, load: (load(), False)
            ):
                report = client.get('/macro/monthly').get_json()
                self.assertEqual(client.get('/macro/monthly?group=unknown').status_code, 400)
                self.assertEqual(client.get('/macro/monthly?group=exports').json['items'], [])
        item, = report['items']
        self.assertEqual(item['values'], {'2023-12': -1, '2024-02': 0})
        self.assertEqual(item['latest'], '2024-02')
        self.assertEqual(item['sources'], ['A', 'B'])
