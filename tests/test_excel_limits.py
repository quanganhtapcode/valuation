import unittest
from unittest.mock import patch

from flask import Flask

from backend.routes import downloads, market_exports
from backend.services import export_jobs


class ExcelLimitTests(unittest.TestCase):
    def status(self, view, query):
        with Flask(__name__).test_request_context(f"/?{query}"):
            result = view()
        return result[1] if isinstance(result, tuple) else result.status_code

    def test_financial_excel_stops_at_100_tickers(self):
        # Past the limit check, a missing database or R2 gives another status.
        with (patch.object(downloads, "db_file", return_value="/nonexistent.sqlite"),
              patch.object(downloads, "get_r2_client") as r2):
            r2.return_value.is_configured = False
            for count, excel, archive in ((100, 500, 503), (101, 413, 413)):
                tickers = [f"T{number}" for number in range(count)]
                with patch.object(downloads, "_selected_market_tickers", return_value=tickers):
                    self.assertEqual(self.status(downloads.financial_bulk_export, "scope=market&format=xlsx"), excel)
                    self.assertEqual(self.status(downloads.financial_bulk_export, "scope=market&format=csv"), 500)
                    self.assertEqual(self.status(downloads.stock_excel_bulk, "scope=market&exchanges=HOSE"), archive)

    def test_ready_made_packs_hold_no_excel(self):
        for lang in ("vi", "en"):
            self.assertTrue(all("format=csv" in pack["query"] for pack in export_jobs.packs(lang)))

    def test_market_excel_covers_one_year(self):
        cases = {
            "": False, "from=2024-01-01": False, "from=2024-01-01&to=2024-12-31": True,
            "from=2024-01-01&to=2025-01-01": False,
        }
        for dates, allowed in cases.items():
            for fmt in ("xlsx", "csv"):
                with patch.object(market_exports, "read_connection", side_effect=OSError):
                    status = self.status(market_exports.export_market, f"dataset=fund-nav&format={fmt}&{dates}")
                self.assertEqual(status, 503 if allowed or fmt == "csv" else 413, (dates, fmt))

    def test_macro_excel_covers_any_period(self):
        for dates in ("", "from=2009-01-01", "to=2024-12-31"):
            with patch.object(market_exports, "read_connection", side_effect=OSError):
                self.assertEqual(self.status(market_exports.export_market, f"dataset=macro-prices&format=xlsx&{dates}"), 503)

    def test_snapshots_need_no_dates(self):
        self.assertTrue(market_exports.excel_range_ok(market_exports.DATASETS["companies"], {}))

    def test_chosen_columns_only(self):
        companies = market_exports.DATASETS["companies"]
        args = {"layout": "standard", "columns": "exchange,symbol"}
        self.assertEqual(list(market_exports.export_columns(companies, args)), ["symbol", "exchange"])
        everything = market_exports.export_columns(companies, {"layout": "standard"})
        self.assertFalse({"fetched_at_utc", "source_listing_code"} & set(everything))
        for bad in ("fetched_at_utc", "symbol;drop"):
            with self.assertRaises(ValueError):
                market_exports.export_columns(companies, {"layout": "standard", "columns": bad})


if __name__ == "__main__":
    unittest.main()
