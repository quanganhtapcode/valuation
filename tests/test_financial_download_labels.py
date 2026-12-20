import csv
import io
import sqlite3
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

from flask import Flask
from openpyxl import load_workbook

from backend.routes import downloads
from backend.services.financial_export import fields


class FinancialDownloadLabelTests(unittest.TestCase):
    def setUp(self):
        self.app = Flask(__name__)
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.db = Path(self.tmp.name) / "financial.sqlite"
        with sqlite3.connect(self.db) as connection:
            connection.execute(
                "CREATE TABLE note (ticker TEXT, period_kind TEXT, year_report INTEGER, "
                "quarter_report INTEGER, length_report INTEGER, public_date TEXT, "
                "noc35 REAL, noc159 REAL, noc160 REAL, noc161 REAL)"
            )
            connection.executemany(
                "INSERT INTO note VALUES (?, 'YEAR', 2025, 0, 5, '2026-03-01', 20, 12, 10, 2)",
                [("FPT",), ("GEX",)],
            )
        self.labels = fields.financial_labels("NOTE")

    def export(self, format_name, tickers):
        with (
            patch.object(downloads, "db_file", return_value=self.db),
            patch.object(downloads, "_selected_market_tickers", return_value=tickers),
            patch.object(
                downloads, "vietcap_template_fields",
                return_value={"note": (("noc35", "Nguyên giá TSCĐHH", 1),)},
            ),
            self.app.test_request_context(
                f"/?format={format_name}&tables=note&from_year=2025&to_year=2025"
            ),
        ):
            response = downloads.financial_bulk_export()
            self.assertEqual(response.status_code, 200)
            response.direct_passthrough = False
            try:
                return io.BytesIO(response.get_data())
            finally:
                response.close()

    def test_single_workbook_includes_verified_fields_missing_from_template(self):
        workbook = load_workbook(self.export("xlsx", ["FPT"]), read_only=True)
        try:
            self.assertEqual(workbook.sheetnames, ["Note"])
            rows = dict(workbook["Note"].iter_rows(min_row=9, max_col=2, values_only=True))
            self.assertEqual(rows["Nguyên giá TSCĐHH"], 20)
            self.assertEqual(rows[self.labels["noc159"]], 12)
            self.assertEqual(rows[self.labels["noc160"]], 10)
            self.assertEqual(rows[self.labels["noc161"]], 2)
        finally:
            workbook.close()

    def test_csv_and_multi_ticker_xlsx_include_matching_dictionary_labels(self):
        with zipfile.ZipFile(self.export("csv", ["FPT", "GEX"])) as archive:
            data = list(csv.DictReader(io.StringIO(archive.read("Note.csv").decode("utf-8-sig"))))
            self.assertEqual([row["noc159"] for row in data], ["12.0", "12.0"])
            self.assertIn(
                f"| `noc159` | {self.labels['noc159']} |",
                archive.read("README.md").decode("utf-8"),
            )
        workbook = load_workbook(self.export("xlsx", ["FPT", "GEX"]), read_only=True)
        try:
            self.assertIn(
                ("Note", "noc159", self.labels["noc159"]),
                list(workbook["Field Dictionary"].values),
            )
        finally:
            workbook.close()
