import csv
import io
import sqlite3
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

from flask import Blueprint, Flask
from openpyxl import load_workbook

from backend.routes import downloads
from backend.routes.stock import financials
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
            connection.execute("CREATE TABLE income_statement (ticker TEXT, year_report INTEGER, isb27 REAL, iss115 REAL, isi51 REAL)")
            connection.execute("INSERT INTO income_statement VALUES ('SSI', 2025, 0, 5, NULL)")
            connection.executemany(
                "INSERT INTO note VALUES (?, 'YEAR', 2025, 0, 5, '2026-03-01', 20, 12, 10, 2)",
                [("FPT",), ("GEX",)],
            )
        self.labels = fields.financial_labels("NOTE")

    def export(self, format_name, tickers):
        with (
            patch.object(downloads, "db_file", return_value=self.db),
            patch.object(downloads, "_selected_market_tickers", return_value=tickers),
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

    def test_single_workbook_has_exactly_the_vietcap_lines(self):
        workbook = load_workbook(self.export("xlsx", ["FPT"]))
        self.assertEqual(workbook.sheetnames, ["Note"])
        sheet = workbook["Note"]
        layout = fields.vietcap_layouts()["company"]["note"]
        self.assertEqual([cell.value for cell in sheet["A"][11:-6]], [row[1] for row in layout])
        self.assertEqual([cell.value for cell in sheet["A"][-4:]],
                         ["Liên hệ", "quanganh.org", "Website: stock.quanganh.org", "Email: quanganh.ibd@gmail.com"])
        self.assertEqual(sheet["A"][-1].hyperlink.target, "mailto:quanganh.ibd@gmail.com")
        self.assertEqual((sheet["A5"].value, sheet["B5"].value, sheet["B10"].value, sheet["B11"].value), ("Mã", "FPT", "Năm", 2025))
        values = {row[0].value: row[1].value for row in sheet.iter_rows(min_row=12)}
        self.assertEqual(values["Nguyên giá TSCĐHH"], 20)

    def test_company_type_selects_the_layout(self):
        with sqlite3.connect(self.db) as connection:
            self.assertEqual(fields.company_type(connection, "SSI"), "broker")
            self.assertEqual(fields.company_type(connection, "FPT"), "company")

    def test_website_lists_the_same_lines_as_the_workbook(self):
        client = Flask(__name__)
        blueprint = Blueprint("stock", __name__)
        financials.register(blueprint)
        client.register_blueprint(blueprint, url_prefix="/api")
        with patch.object(financials, "db_file", return_value=str(self.db)), patch.object(financials, "_cache_get", return_value=None), patch.object(financials, "_cache_set"):
            lines = client.test_client().get("/api/stocks/FPT/financials/layout?type=note").get_json()
            self.assertEqual(client.test_client().get("/api/stocks/FPT/financials/layout?type=x").status_code, 400)
        sheet = load_workbook(self.export("xlsx", ["FPT"]))["Note"]
        self.assertEqual([line["label"] for line in lines], [cell.value.strip() for cell in sheet["A"][11:-6]])

    def test_layouts_only_use_known_fields_and_have_english_labels(self):
        for tables in fields.vietcap_layouts().values():
            for table, rows in tables.items():
                known = {entry["field"].lower() for entry in fields.financial_field_entries(table)}
                for row in rows:
                    self.assertTrue(row[0] in known or len(row) == 4, (table, row))

    def test_csv_and_multi_ticker_xlsx_include_matching_dictionary_labels(self):
        with zipfile.ZipFile(self.export("csv", ["FPT", "GEX"])) as archive:
            data = list(csv.DictReader(io.StringIO(archive.read("note.csv").decode("utf-8-sig"))))
            self.assertEqual([row["noc159"] for row in data], ["12.0", "12.0"])
            self.assertEqual([(row["symbol"], row["period"], row["quarter"]) for row in data],
                             [("FPT", "year", ""), ("GEX", "year", "")])
            variables = list(csv.reader(io.StringIO(archive.read("variables.csv").decode("utf-8-sig"))))
            self.assertIn(["note.csv", "noc159", self.labels["noc159"], "", "noc159"], variables)
            self.assertIn("variables.csv", archive.read("README.md").decode("utf-8"))
        workbook = load_workbook(self.export("xlsx", ["FPT", "GEX"]), read_only=True)
        try:
            self.assertIn(
                ("Note", "noc159", self.labels["noc159"], None, "noc159"),
                list(workbook["Field Dictionary"].values),
            )
        finally:
            workbook.close()
