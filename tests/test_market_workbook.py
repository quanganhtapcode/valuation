import io
import unittest
from datetime import datetime

from flask import Flask
from openpyxl import load_workbook

from backend.services.market_workbook import HEADER_ROW, write_market_workbook


class MarketWorkbookTests(unittest.TestCase):
    def build(self, fields, rows, **options):
        target = io.BytesIO()
        with Flask(__name__).test_request_context("/?label_lang=vi"):
            write_market_workbook(target, title="Giá", source="Vietcap", note="", fields=fields, rows=rows,
                                  labels={field: field for field in fields}, symbols=["FPT"], **options)
        return load_workbook(io.BytesIO(target.getvalue())).worksheets[0]

    def test_cells_are_dates_and_formatted_numbers(self):
        sheet = self.build(["symbol", "date", "close_vnd", "change_pct"],
                           [("FPT", "2026-01-05", 95000, 1.25), ("FPT", "2026-01-06", None, -2)])
        self.assertEqual([cell.value for cell in sheet[HEADER_ROW]], ["symbol", "Ngày", "close_vnd (VND)", "change_pct (%)"])
        row = sheet[HEADER_ROW + 1]
        self.assertEqual(row[1].value, datetime(2026, 1, 5))
        self.assertEqual([cell.number_format for cell in row[1:]], ["dd/mm/yyyy", "#,##0", "#,##0.00"])
        self.assertIsNone(sheet[HEADER_ROW + 2][2].value)
        self.assertEqual((sheet.freeze_panes, sheet.auto_filter.ref), (f"A{HEADER_ROW + 1}", "A8:D10"))
        self.assertEqual(sheet["B4"].value, "05/01/2026 – 06/01/2026")

    def test_text_is_never_a_formula_and_series_get_names(self):
        sheet = self.build(["symbol", "title"], [("GC=F", "=1+1"), ("NEW", "-x")], series={"GC=F": ("Vàng", "USD/oz")})
        self.assertEqual([cell.value for cell in sheet[HEADER_ROW + 1]], ["GC=F", "Vàng", "USD/oz", "=1+1"])
        self.assertEqual(sheet[HEADER_ROW + 1][3].data_type, "s")
        self.assertEqual([cell.value for cell in sheet[HEADER_ROW + 2]][0::3], ["NEW", "-x"])


if __name__ == "__main__":
    unittest.main()
