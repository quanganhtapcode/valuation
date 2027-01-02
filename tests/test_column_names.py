import io
import re
import sqlite3
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

import pandas as pd
from flask import Flask

from backend.routes.market_exports import DATASETS, export_market
from backend.services.export_labels import LABELS
from backend.services.financial_export import fields
from backend.services.financial_export.metrics import metric_unit, metric_value
from backend.services.financial_export.names import NAMES, UNITS


class ColumnNameTests(unittest.TestCase):
    def test_every_statement_line_has_one_short_name(self):
        known = {entry["field"].lower(): entry for table in ("income_statement", "balance_sheet", "cash_flow")
                 for entry in fields.financial_field_entries(table)}
        unnamed = {field for field, entry in known.items() if entry["titleEn"].startswith("Unused")}
        self.assertEqual(set(NAMES), set(known) - unnamed)
        self.assertEqual(len(set(NAMES.values())), len(NAMES))
        for name in NAMES.values():
            self.assertRegex(name, r"^[a-z][a-z0-9_]{1,31}$")
        self.assertFalse(set(NAMES.values()) & set(fields.CSV_METADATA_HEADERS))
        self.assertLessEqual(set(UNITS), set(NAMES.values()))

    def test_metrics_use_the_units_of_the_market_files(self):
        self.assertEqual(metric_value("roe", 0.2601821724), 26.018217)
        self.assertEqual(metric_value("cir", -0.3157286406), 31.572864)
        self.assertIsNone(metric_value("pe", 0))
        self.assertEqual(metric_value("current_ratio", 0), 0)
        self.assertIsNone(metric_value("current_ratio", 0, bank=True))
        self.assertEqual(metric_value("dividend_yield", 0, bank=True), 0)
        for field, _, _ in fields.STOCK_METRIC_COLUMNS:
            if field != "period_date":
                self.assertTrue(metric_unit(field), field)


class MacroShapeTests(unittest.TestCase):
    app = Flask(__name__)

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        path = Path(folder.name) / "macro.sqlite"
        with sqlite3.connect(path) as db:
            db.execute("CREATE TABLE macro_series(symbol,date,value)")
            db.executemany("INSERT INTO macro_series VALUES (?,?,?)", [
                ("VN_CPI_YOY_M", "2026-09-30", 5.08), ("FX_USDVND_D", "2026-09-29", 25970), ("FX_USDVND_D", "2026-09-30", 25959)])
        patcher = patch.dict(DATASETS, {"macro-prices": replace(DATASETS["macro-prices"], path=lambda: path)})
        patcher.start()
        self.addCleanup(patcher.stop)

    def get(self, query):
        with self.app.test_request_context("/?dataset=macro-prices&layout=standard&" + query):
            response = export_market()
            response.direct_passthrough = False
            return io.BytesIO(response.get_data())

    def test_old_credit_code_selects_one_month_end_history(self):
        with sqlite3.connect(DATASETS["macro-prices"].path()) as db:
            db.execute("INSERT INTO macro_series VALUES ('VN_CREDIT_VS_DEC_M','2024-02-29',0)")
        data = pd.read_csv(self.get("format=csv&symbols=VN_CREDIT_GROWTH_YTD,VN_CREDIT_CALC_YTD"))
        self.assertEqual(data.symbol.tolist(), ["VN_CREDIT_VS_DEC_M"])
        self.assertEqual(data.value.tolist(), [0])

    def test_long_rows_carry_the_unit(self):
        data = pd.read_csv(self.get("format=csv"))
        self.assertEqual(list(data.columns), ["symbol", "date", "value", "unit"])
        self.assertEqual(dict(zip(data.symbol, data.unit)), {"VN_CPI_YOY_M": "%", "FX_USDVND_D": "VND"})
        for lang in ("vi", "en"):
            self.assertEqual(len(pd.read_stata(self.get("format=dta&label_lang=" + lang))), 3)

    def test_wide_has_a_column_per_series(self):
        data = pd.read_csv(self.get("format=csv&shape=wide"))
        self.assertEqual(list(data.columns), ["date", "VN_CPI_YOY_M", "FX_USDVND_D"])
        self.assertEqual(data.FX_USDVND_D.tolist(), [25970, 25959])
        self.assertTrue(pd.isna(data.VN_CPI_YOY_M[0]))
        with pd.read_stata(self.get("format=dta&shape=wide&label_lang=en"), iterator=True) as reader:
            labels = reader.variable_labels()
        self.assertTrue(re.search(r"\(%\)$", labels["VN_CPI_YOY_M"]))
        self.assertTrue(all(len(label) <= 80 for label in labels.values()))

    def test_labels_cover_the_new_columns(self):
        self.assertLessEqual({"value", "unit", "period"}, set(LABELS))


if __name__ == "__main__":
    unittest.main()
