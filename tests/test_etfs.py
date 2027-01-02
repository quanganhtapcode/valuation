import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

from backend import security_master
from backend.updater import price_history
from backend.updater.adjusted_prices import AdjustedPriceUpdater
from scripts import ticker_catalog
from scripts.fetch import vci_company


class EtfTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = lambda name: str(Path(folder.name) / f"{name}.sqlite")
        with closing(sqlite3.connect(self.path("screening"))) as db:
            db.executescript("CREATE TABLE screening_data(ticker, exchange); INSERT INTO screening_data VALUES ('FPT','HSX');")
        with closing(sqlite3.connect(self.path("company"))) as db:
            db.executescript(vci_company._COMPANIES_DDL)
            db.executemany("INSERT INTO companies(ticker, organ_name, floor, fetched_at) VALUES (?, ?, ?, 'x')", [
                ("FPT", "Công ty Cổ phần FPT", "HOSE"), ("OLD", "Công ty Cổ phần Cũ", "HOSE"),
                ("E1VFVN30", "Quỹ ETF DCVFMVN30", "HOSE"), ("FUENEW", "Quỹ ETF MỚI", None),
                ("FUCVREIT", "Quỹ Đầu tư Bất động sản Techcom Việt Nam", "HOSE"),
            ])
            db.commit()
        for module in (security_master, price_history, ticker_catalog):
            patcher = patch.object(module, "db_file", self.path)
            patcher.start()
            self.addCleanup(patcher.stop)
        security_master.refresh_security_master()

    def test_etfs_are_listed_apart_from_stocks(self):
        with closing(sqlite3.connect(self.path("company"))) as db:
            rows = {row[0]: row[1:] for row in db.execute("SELECT ticker, security_type, is_active FROM security_master")}
        self.assertEqual(rows, {"FPT": ("stock", 1), "OLD": ("stock", 0), "E1VFVN30": ("etf", 1),
                                "FUENEW": ("etf", 0), "FUCVREIT": ("stock", 0)})
        self.assertEqual(security_master.active_stock_symbols(), ["FPT"])

    def test_only_unadjusted_prices_include_etfs(self):
        self.assertEqual(price_history.PriceHistoryUpdater().get_all_symbols(), ["FPT", "E1VFVN30"])
        self.assertEqual(AdjustedPriceUpdater().get_all_symbols(), ["FPT"])

    def test_web_catalogue_keeps_etfs_out_of_the_stock_list(self):
        self.assertEqual([row["symbol"] for row in ticker_catalog.build_ticker_data()], ["FPT"])
        self.assertEqual(ticker_catalog.build_etfs(), [{
            "symbol": "E1VFVN30", "name": "Quỹ ETF DCVFMVN30", "en_name": "Quỹ ETF DCVFMVN30",
            "sector": "ETF", "en_sector": "ETF", "exchange": "HOSE", "isbank": False}])


if __name__ == "__main__":
    unittest.main()
