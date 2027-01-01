import io
import sqlite3
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

import pandas as pd
from flask import Flask

from backend.routes import downloads
from backend.services.financial_export import statements
from backend.services.stata_export import write_stata


class StataExportTests(unittest.TestCase):
    def test_unicode_dates_and_missing_values(self):
        file = io.BytesIO()
        write_stata(file, ["symbol", "date", "title", "high_vnd", "volume"],
                    [("FPT", "2025-01-03", "Cổ phiếu", None, 0)])
        file.seek(0)
        data = pd.read_stata(file)
        self.assertEqual(data.title[0], "Cổ phiếu")
        self.assertEqual(data.date[0], pd.Timestamp("2025-01-03"))
        self.assertTrue(pd.isna(data.high_vnd[0]))
        self.assertEqual(data.volume[0], 0)

    def test_financial_single_and_zip(self):
        app = Flask(__name__)
        with tempfile.TemporaryDirectory() as tmp:
            db = Path(tmp) / "statement.sqlite"
            sqlite3.connect(db).close()
            with (patch.object(downloads, "_selected_market_tickers", return_value=["FPT", "VCB"]),
                  patch.object(downloads, "db_file", return_value=db),
                  patch.object(downloads, "database_financial_labels", return_value={}),
                  patch.object(statements, "database_financial_labels", return_value={}),
                  patch.object(downloads, "financial_labels", return_value={"isb1": "Doanh thu"}),
                  patch.object(statements, "financial_labels", return_value={"isb1": "Doanh thu"}),
                  patch.object(downloads, "export_fields", return_value=["isb1"]),
                  patch.object(statements, "export_fields", return_value=["isb1"]),
                  patch.object(statements, "financial_records",
                               return_value=[("FPT", "year", 2025, None, "2026-01-31", 12),
                                             ("VCB", "quarter", 2025, 4, None, None)])):
                for tables in ["income_statement", "income_statement,balance_sheet"]:
                    with app.test_request_context("/?format=dta&tables=" + tables):
                        response = downloads.financial_bulk_export()
                        with response:
                            content = io.BytesIO(response.get_data())
                        if "," in tables:
                            with zipfile.ZipFile(content) as archive:
                                self.assertEqual(set(archive.namelist()), {"income_statement.dta", "balance_sheet.dta", "README.txt"})
                                files = [io.BytesIO(archive.read(name)) for name in archive.namelist() if name.endswith(".dta")]
                        else:
                            files = [content]
                        for file in files:
                            data = pd.read_stata(file)
                            self.assertEqual(data.symbol.tolist(), ["FPT", "VCB"])
                            self.assertEqual(data.isb1[0], 12)
                            self.assertTrue(pd.isna(data.isb1[1]))
                            self.assertTrue(pd.isna(data.quarter[0]))
                            self.assertEqual(data.quarter[1], 4)
                            self.assertEqual(data.published_date[0], pd.Timestamp("2026-01-31"))
                            self.assertTrue(pd.isna(data.published_date[1]))
                            self.assertEqual(data.period.tolist(), ["year", "quarter"])
