import csv
import io
import sqlite3
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

import pandas as pd
from flask import Flask
from openpyxl import load_workbook

from backend.market_standard import projection
from backend.services.financial_export import fields as field_config
from backend.routes.market_exports import DATASETS, export_market
from backend.services.export_labels import stata_labels, variable_labels


class ExportLanguageTests(unittest.TestCase):
    app = Flask(__name__)

    def test_all_registered_fields_have_both_labels(self):
        for lang in ("vi", "en"):
            with self.app.test_request_context("/?label_lang=" + lang):
                for table, _, _ in field_config.FINANCIAL_TABLES:
                    labels = field_config.financial_labels(table)
                    fields = [entry["field"].lower() for entry in field_config.financial_field_entries(table)]
                    self.assertTrue(fields)
                    self.assertEqual(set(stata_labels(fields, labels)), set(fields))
                fields = [key for key, _, _ in field_config.STOCK_METRIC_COLUMNS]
                fields += field_config.CSV_METADATA_HEADERS + ["year_report", "quarter_report"]
                for dataset in DATASETS.values():
                    fields.extend(dataset.fields)
                    fields.extend(projection(dataset.table, dataset.fields))
                self.assertEqual(set(stata_labels(fields, variable_labels(fields))), set(fields))

    def test_market_files_keep_codes_and_localize_labels(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "data.sqlite"
            with sqlite3.connect(path) as db:
                db.executescript("""
                    CREATE TABLE stock_price_history(symbol,time,open,high,low,close,volume);
                    INSERT INTO stock_price_history VALUES ('FPT','2025-01-03',10,12,9,11,120);
                """)
            dataset = replace(DATASETS["stock-prices"], path=lambda: path)
            with patch.dict(DATASETS, {"stock-prices": dataset}):
                for lang, label in [("vi", "Giá đóng cửa"), ("en", "Closing price")]:
                    for fmt in ("dta", "csv", "xlsx"):
                        url = f"/?dataset=stock-prices&symbols=FPT&from=2025-01-01&to=2025-12-31&layout=standard&format={fmt}&label_lang={lang}"
                        with self.app.test_request_context(url), export_market() as response:
                            response.direct_passthrough = False
                            content = io.BytesIO(response.get_data())
                        if fmt == "dta":
                            with pd.read_stata(content, iterator=True) as reader:
                                self.assertEqual(reader.variable_labels()["close_vnd"], label)
                                self.assertTrue(all(reader.variable_labels().values()))
                        elif fmt == "csv":
                            header = next(csv.reader(io.StringIO(content.getvalue().decode("utf-8-sig"))))
                            self.assertIn(f"{label} [close_vnd]", header)
                        else:
                            book = load_workbook(content, read_only=True)
                            self.assertIn((f"{label} (VND)", "close_vnd"), list(book.worksheets[1].values))
                            book.close()
