import csv
import io
import contextlib
import sqlite3
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

from flask import Flask
from openpyxl import load_workbook

from backend.market_standard import chart_percent, projection, select_columns
from backend.routes.market_exports import DATASETS, export_market, export_query
from backend.routes.stock.charts import _query_vci_history
from backend.routes.stock.details import _clean_stock_response
from backend.routes.stock.overview import _build_ratio_history
from backend.services.source_priority import _load_screening_rows
from backend.stock_provider import StockDataProvider
from backend.vci_db import VCIDataAccess
from scripts.build_standard_data import build


class StandardDataTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "sample.sqlite"
        self.db = sqlite3.connect(self.path)
        self.addCleanup(self.db.close)
        self.db.executescript("""
            CREATE TABLE stock_price_history(symbol,time,open,high,low,close,volume);
            INSERT INTO stock_price_history VALUES
                ('FPT','2026-01-01',5,6,4,6,0), ('FPT','2026-01-02',5,6,4,NULL,3),
                ('FPT','2026-01-03',5,6,4,7,10);
            CREATE TABLE screening_data(ticker,exchange,ttmRoe,netMargin);
            INSERT INTO screening_data VALUES ('FPT','HSX',0.5,0);
        """)

    def test_exports_are_opt_in_and_preserve_input(self):
        dataset = replace(DATASETS["stock-prices"], path=lambda: self.path)
        app = Flask(__name__)
        with patch.dict(DATASETS, {"stock-prices": dataset}):
            for fmt in ("csv", "xlsx"):
                with app.test_request_context(f"/?dataset=stock-prices&symbols=fpt&from=2026-01-01&to=2026-12-31&layout=standard&format={fmt}"):
                    response = export_market()
                    response.direct_passthrough = False
                    data = response.get_data()
                    response.close()
                if fmt == "csv":
                    rows = list(csv.reader(io.StringIO(data.decode("utf-8-sig"))))
                else:
                    book = load_workbook(io.BytesIO(data), read_only=True)
                    rows = list(book.worksheets[0].values)[9:13]
                    book.close()
                statuses = ["ok", "missing_ohlc", "outside_range"] if fmt == "csv" else ["Hợp lệ", "Thiếu giá", "Giá ngoài biên độ"]
                self.assertEqual(rows[0][1], "date" if fmt == "csv" else "Ngày")
                self.assertEqual([r[-1] for r in rows[1:]], statuses)
                self.assertIn(rows[2][5], (None, ""))
            sql, args = export_query(dataset, {"symbols": "FPT"})
            self.assertEqual([d[0] for d in self.db.execute(sql, args).description], dataset.fields)
            with self.assertRaises(ValueError):
                export_query(dataset, {"symbols": "FPT", "layout": "bad"})

    def test_exchange_and_units(self):
        fields = projection("screening_data", ["ticker", "exchange", "ttmRoe", "netMargin"])
        row = self.db.execute(f"SELECT {select_columns(fields)} FROM screening_data").fetchone()
        self.assertEqual(row, ("FPT", "HOSE", .5, 0))
        with patch("backend.services.source_priority.db_file", return_value=self.path):
            self.assertEqual(_load_screening_rows(["FPT"])["FPT"]["roe"], .5)
        self.assertEqual(chart_percent(1.25), 125)
        self.assertEqual(chart_percent(-1.2), -120)
        self.assertIsNone(chart_percent(None))
        self.assertIsNone(chart_percent(float("inf")))

    def test_annual_rows_are_not_an_extra_quarter(self):
        self.db.executescript("""
            CREATE TABLE stats_financial_history(ticker,year_report,quarter_report,pe,pb,ps,roe,roa,
                gross_margin,after_tax_margin,net_interest_margin,car,casa_ratio,npl,ldr,debt_to_equity,
                current_ratio,quick_ratio,cash_ratio);
            INSERT INTO stats_financial_history(ticker,year_report,quarter_report,pe,roe,after_tax_margin)
                VALUES ('FPT',2025,4,11,1.25,0),('FPT',2025,5,9,0.005,NULL);
        """)
        rows = _query_vci_history(str(self.path), "FPT", "quarter")
        self.assertEqual(len(rows), 1)
        self.assertEqual((rows[0]["roe"], rows[0]["netMargin"]), (125, 0))
        provider = StockDataProvider.__new__(StockDataProvider)
        provider.vci = VCIDataAccess()
        provider._company_profiles_cache = {}
        with (patch("backend.vci_db.db_file", return_value=self.path),
              patch.object(provider.vci, "get_overview_data", return_value={"name": "FPT", "floor_price": 44})):
            data = provider._get_data_from_db("FPT", "year")
        self.assertEqual(data["floor"], 44)
        annual = _build_ratio_history(data)["history"]
        self.assertEqual([(r["period"], r["pe"], r["roe"]) for r in annual], [("2025", 9, .5)])
        self.assertEqual(_clean_stock_response(data)["history"][0]["roe"], .5)

    def test_failed_build_does_not_replace_previous_snapshot(self):
        out = self.path.with_name("snapshot.sqlite")
        out.write_bytes(b"previous")
        with patch("scripts.build_standard_data.sources", return_value=[
            ("stock_prices", self.path, "stock_price_history", ["unknown"])
        ]):
            with self.assertRaises(ValueError):
                build(out)
        self.assertEqual(out.read_bytes(), b"previous")

    def test_exchange_move_refreshes_companies_and_screener_together(self):
        from scripts.sync_standard_data import refresh, source_groups

        linked = [group for group in source_groups()
                  if {"companies", "screener"} & {name for tables in group.values() for name, _, _ in tables}]
        self.assertEqual(len(linked), 1)
        screening, company = self.path.with_name("s.sqlite"), self.path.with_name("c.sqlite")
        for path, table in ((screening, "screener_src"), (company, "companies_src")):
            with contextlib.closing(sqlite3.connect(path)) as db, db:
                db.execute(f"CREATE TABLE {table}(ticker TEXT, exchange TEXT)")
                db.execute(f"INSERT INTO {table} VALUES ('CEO','HSX')")
        out = sqlite3.connect(":memory:", uri=True)
        self.addCleanup(out.close)
        out.executescript("""
            CREATE TABLE inventory(dataset TEXT PRIMARY KEY, source_file, row_count, copied_at_utc);
            CREATE TABLE field_dictionary(dataset, field, source_table, source_expression, data_type);
            CREATE TABLE stock_metrics_provenance(field);
            CREATE TABLE screener(symbol TEXT, exchange TEXT) STRICT;
            CREATE TABLE companies(symbol TEXT, exchange TEXT) STRICT;
            INSERT INTO screener VALUES ('CEO','HNX');
            INSERT INTO companies VALUES ('CEO','HNX');
        """)
        group = {company: [("companies", "companies_src", None)], screening: [("screener", "screener_src", None)]}
        with self.assertRaises(ValueError):
            refresh(out, {company: group[company]})
        self.assertEqual(out.execute("SELECT exchange FROM companies").fetchone(), ("HNX",))
        refresh(out, group)
        for table in ("companies", "screener"):
            self.assertEqual(out.execute(f"SELECT exchange FROM {table}").fetchone(), ("HOSE",))

    def test_refresh_is_atomic_and_skips_unchanged_sources(self):
        from scripts.sync_standard_data import refresh

        self.db.executescript("""
            CREATE TABLE sample(ticker TEXT, time TEXT);
            INSERT INTO sample VALUES ('fpt','2026-01-01');
        """)
        out = sqlite3.connect(":memory:", uri=True)
        self.addCleanup(out.close)
        out.executescript("""
            CREATE TABLE inventory(dataset TEXT PRIMARY KEY, source_file, row_count, copied_at_utc);
            CREATE TABLE field_dictionary(dataset, field, source_table, source_expression, data_type);
            CREATE TABLE sample(symbol TEXT, date TEXT) STRICT;
            INSERT INTO sample VALUES ('OLD','2025-01-01');
        """)
        tables = [("sample", "sample", None)]
        with patch("scripts.sync_standard_data.validate_snapshot", side_effect=ValueError):
            with self.assertRaises(ValueError):
                refresh(out, {self.path: tables})
        self.assertEqual(out.execute("SELECT symbol FROM sample").fetchone(), ("OLD",))
        with patch("scripts.sync_standard_data.validate_snapshot") as check:
            refresh(out, {self.path: tables})
            refresh(out, {self.path: tables})
            check.assert_called_once()
        self.assertEqual(out.execute("SELECT * FROM sample").fetchall(), [("FPT", "2026-01-01")])
