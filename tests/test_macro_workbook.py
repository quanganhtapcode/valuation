import io
import unittest
from datetime import datetime

from flask import Flask
from openpyxl import load_workbook

from backend.services.macro_series import SERIES
from backend.services.macro_workbook import write_macro_workbook

ROWS = [
    ("VN_EXP_TEA", "2025-01-31", 10.0, "SSI Research"), ("VN_EXP_TEA", "2025-02-28", 12.5, "AriStock"),
    ("VN_EXP_TEA", "2026-01-31", 11.0, "AriStock"), ("VN_EXP_RICE", "2025-02-28", 400.0, "AriStock"),
    ("VN_GDP_YOY", "2025-09-30", 8.25, "TradingView"), ("VN_GDP_GROWTH", "2024-12-31", 7.09, "World Bank"),
    ("USDVND", "2026-01-02", 26295.0, "TradingView"), ("USDVND", "2026-01-05", 26269.0, "TradingView"),
    ("USDVND_CENTRAL", "2026-01-05", 25100.0, "Algolab"),
]


class MacroWorkbookTests(unittest.TestCase):
    def build(self, rows=ROWS, **options):
        target = io.BytesIO()
        with Flask(__name__).test_request_context("/?label_lang=vi"):
            write_macro_workbook(target, title="Vĩ mô", source="S", note="N", rows=rows, **options)
        return load_workbook(io.BytesIO(target.getvalue()))

    def test_periods_run_across_and_days_down(self):
        book = self.build()
        self.assertEqual(book.sheetnames, ["Tổng quan", "Theo tháng", "Theo quý", "Theo năm", "Theo ngày", "Nguồn"])
        months = [[cell.value for cell in row] for row in book["Theo tháng"]]
        self.assertEqual(months[0][3:], ["01/2025", "02/2025", "01/2026"])
        self.assertEqual({row[0]: row[3:] for row in months[1:]},
                         {"VN_EXP_RICE": [None, 400, None], "VN_EXP_TEA": [10, 12.5, 11]})
        self.assertEqual(book["Theo quý"]["D1"].value, "Q3/2025")
        self.assertEqual(book["Theo năm"]["D1"].value, "2024")
        days = [[cell.value for cell in row] for row in book["Theo ngày"]]
        self.assertEqual(days[2:], [["Mã", "USDVND", "USDVND_CENTRAL"], [datetime(2026, 1, 2), 26295, None], [datetime(2026, 1, 5), 26269, 25100]])

    def test_overview_compares_with_last_year(self):
        rows = {row[0].value: row for row in self.build()["Tổng quan"].iter_rows() if row[0].value in SERIES}
        tea = rows["VN_EXP_TEA"]
        self.assertEqual([tea[3].value, tea[4].value, tea[5].value, tea[6].value], ["01/2026", 11, "02/2025", 12.5])
        self.assertAlmostEqual(tea[7].value, 0.1)
        self.assertIsNone(rows["VN_GDP_YOY"][7].value)
        earlier = [("VN_GDP_YOY", "2024-09-30", 7.43, "TradingView"), ("USDVND", "2025-01-03", 25000.0, "TradingView")]
        book = self.build(history=earlier)
        rows = {row[0].value: row for row in book["Tổng quan"].iter_rows() if row[0].value in SERIES}
        self.assertAlmostEqual(rows["VN_GDP_YOY"][7].value, 0.82)  # a rate: points, not growth
        self.assertAlmostEqual(rows["USDVND"][7].value, 26269 / 25000 - 1)
        self.assertEqual(book["Theo quý"].max_column, 4)  # the earlier quarter is only for comparing

    def test_charts_and_sources(self):
        rows = [("VN_EXP_TEA", f"2025-{month:02d}-28", float(month), "SSI Research" if month < 4 else "AriStock") for month in range(1, 9)]
        book = self.build(rows)
        self.assertEqual(len(book["Biểu đồ"]._charts), 1)
        self.assertEqual(book["Biểu đồ"]._charts[0].series[0].val.numRef.f, "'Theo tháng'!$D$2:$K$2")
        self.assertEqual(book["Nguồn"]["G2"].value, "SSI Research (01/2025 – 03/2025); AriStock (04/2025 – 08/2025)")


if __name__ == "__main__":
    unittest.main()
