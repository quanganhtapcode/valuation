import contextlib
import sqlite3
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

from flask import Blueprint, Flask

from backend.routes.market_exports import DATASETS, export_market, standard_columns
from scripts.fetch import vci_company, vci_screener
from scripts.fetch.hose_boards import store_boards


class HoseBoardTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "company.sqlite"
        self.db = sqlite3.connect(self.path)
        self.addCleanup(self.db.close)
        self.db.executescript("""
            CREATE TABLE companies(ticker TEXT, organ_name TEXT, en_organ_name TEXT, icb_name3 TEXT);
            INSERT INTO companies VALUES ('FPT','FPT VN','FPT EN','Phần mềm');
        """)
        store_boards(self.db, {"PRIME": {"FPT", "VCB"}, "STANDARD": {"KSV"}}, "2026-12-31T00:00:00+00:00")

    def rows(self):
        return dict(self.db.execute("SELECT ticker, board FROM hose_boards"))

    def test_refresh_moves_shares_between_boards(self):
        store_boards(self.db, {"PRIME": {"FPT", "KSV"}, "STANDARD": {"VCB"}}, "2027-01-01T00:00:00+00:00")
        self.assertEqual(self.rows(), {"FPT": "PRIME", "KSV": "PRIME", "VCB": "STANDARD"})

    def test_bad_responses_keep_the_stored_list(self):
        before = self.rows()
        for prime, standard in ((set(), {"KSV"}), ({"FPT", "VCB"}, set()),
                                ({"FPT", "KSV"}, {"KSV"}), ({"FPT"}, {"KSV"})):
            with self.assertRaises(ValueError):
                store_boards(self.db, {"PRIME": prime, "STANDARD": standard}, "x")
            self.assertEqual(self.rows(), before)

    def test_export_lists_every_share_with_its_board(self):
        dataset = replace(DATASETS["hose-boards"], path=lambda: self.path)
        with patch.dict(DATASETS, {"hose-boards": dataset}), Flask(__name__).test_request_context(
                "/?dataset=hose-boards&layout=standard"):
            response = export_market()
            response.direct_passthrough = False
            lines = response.get_data(as_text=True).lstrip("\ufeff").splitlines()
        self.assertEqual(lines[0], "symbol,board,name,name_en,icb_name3")
        self.assertEqual([line.split(",")[:2] for line in lines[1:]],
                         [["FPT", "PRIME"], ["KSV", "STANDARD"], ["VCB", "PRIME"]])

    def test_directory_holds_the_board(self):
        board = standard_columns(DATASETS["companies"])["board"]
        self.db.execute("INSERT INTO companies(ticker) VALUES ('BSR')")
        self.assertEqual(dict(self.db.execute(f"SELECT ticker, {board} FROM companies")), {"FPT": "PRIME", "BSR": None})

    def test_screener_filters_by_board(self):
        from backend.routes.market import valuation_chart
        from backend.security_master import refresh_security_master

        folder = self.path.parent
        with contextlib.closing(sqlite3.connect(folder / "screening.sqlite")) as db:
            vci_screener.ensure_schema(db)
            vci_screener.upsert_items(db, [
                {"ticker": "FPT", "exchange": "HSX"}, {"ticker": "KSV", "exchange": "HSX"},
                {"ticker": "BSR", "exchange": "UPCOM"},
            ], "2026-12-31T00:00:00Z")
        company = folder / "directory.sqlite"
        with contextlib.closing(sqlite3.connect(company)) as db:
            db.executescript(vci_company._COMPANIES_DDL)
            db.executemany("INSERT INTO companies(ticker, fetched_at) VALUES (?, 'x')", [("FPT",), ("KSV",), ("BSR",)])
            db.commit()
        refresh_security_master(str(company), str(folder / "screening.sqlite"))
        paths = {"screening": folder / "screening.sqlite", "company": company}
        app, bp = Flask(__name__), Blueprint("market", __name__)
        with (patch.object(valuation_chart, "db_file", lambda name: str(paths.get(name, folder / "none"))),
              patch.object(valuation_chart, "cache_func", lambda: lambda key, ttl, run: (run(), False))):
            valuation_chart.register(bp)
            app.register_blueprint(bp)

            def boards(query):
                body = app.test_client().get("/screener?" + query).get_json()
                return {item["ticker"]: item["board"] for item in body["items"]}

            # The board list may not have been fetched yet.
            self.assertEqual(boards(""), {"FPT": None, "KSV": None, "BSR": None})
            with contextlib.closing(sqlite3.connect(company)) as db:
                store_boards(db, {"PRIME": {"FPT"}, "STANDARD": {"KSV"}}, "x")
            self.assertEqual(boards(""), {"FPT": "PRIME", "KSV": "STANDARD", "BSR": None})
            self.assertEqual(boards("board=prime"), {"FPT": "PRIME"})
            self.assertEqual(boards("board=STANDARD"), {"KSV": "STANDARD"})
            self.assertEqual(app.test_client().get("/screener?board=x").status_code, 400)

    def test_heatmap_filters_by_board(self):
        from backend.routes.market import heatmap

        screening = self.path.parent / "screening.sqlite"
        with contextlib.closing(sqlite3.connect(screening)) as db:
            vci_screener.ensure_schema(db)
            vci_screener.upsert_items(db, [
                {"ticker": ticker, "exchange": exchange, "marketCap": 1e12, "viSector": "Khác"}
                for ticker, exchange in (("FPT", "HSX"), ("KSV", "HSX"), ("BSR", "UPCOM"))
            ], "2026-12-31T00:00:00Z")
        paths = {"screening": str(screening), "company": str(self.path)}
        app, bp = Flask(__name__), Blueprint("market", __name__)
        with (patch.object(heatmap, "db_file", paths.get), patch.object(heatmap, "VCIClient") as client,
              patch.object(heatmap, "cache_func", lambda: lambda key, ttl, run: (run(), False))):
            client._is_trading_hours.return_value = False
            heatmap.register(bp)
            app.register_blueprint(bp)

            def tickers(query):
                body = app.test_client().get("/heatmap?" + query).get_json()
                return {stock["ticker"] for sector in body["sectors"] for stock in sector["stocks"]}

            self.assertEqual(tickers("board=PRIME"), {"FPT"})
            self.assertEqual(tickers("board=standard"), {"KSV"})
            self.assertEqual(tickers("exchange=HSX"), {"FPT", "KSV"})
            self.assertEqual(tickers("exchange=UPCOM"), {"BSR"})
            self.assertEqual(app.test_client().get("/heatmap?board=x").status_code, 400)


if __name__ == "__main__":
    unittest.main()
