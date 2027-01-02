import io
import unittest
from datetime import datetime

from flask import Flask
from openpyxl import load_workbook

from backend.services.macro_series import GROUP_NAMES, SERIES
from backend.services.macro_workbook import write_macro_workbook

ROWS = [
    ("VN_EXPORT_TEA_M", "2025-01-31", 10.0), ("VN_EXPORT_TEA_M", "2025-02-28", 12.5),
    ("VN_EXPORT_TEA_M", "2026-01-31", 11.0), ("VN_EXPORT_RICE_M", "2025-02-28", 400.0),
    ("VN_GDP_YOY_Q", "2025-09-30", 8.25), ("VN_GDP_YOY_Y", "2024-12-31", 7.09),
    ("FX_USDVND_D", "2026-01-02", 26295.0), ("FX_USDVND_D", "2026-01-05", 26269.0),
    ("FX_USDVND_CENTRAL_D", "2026-01-05", 25100.0),
]


class MacroWorkbookTests(unittest.TestCase):
    def build(self, rows=ROWS, **options):
        target = io.BytesIO()
        with Flask(__name__).test_request_context("/?label_lang=vi"):
            write_macro_workbook(target, title="Vĩ mô", rows=rows, **options)
        return load_workbook(io.BytesIO(target.getvalue()))

    def test_periods_run_across_and_days_down(self):
        book = self.build()
        self.assertEqual(book.sheetnames, ["Tổng quan", "Theo tháng", "Theo quý", "Theo năm", "Theo ngày"])
        months = [[cell.value for cell in row] for row in book["Theo tháng"]][3:-5]  # without the banner and contact lines
        self.assertEqual(months[4], ["Chỉ tiêu", "Đơn vị", "Mã", 2025, None, 2026])  # years over their months
        self.assertEqual(months[5][3:], ["01/2025", "02/2025", "01/2026"])
        self.assertEqual(months[6], ["Xuất khẩu theo mặt hàng", *[None] * 5])
        self.assertEqual({row[2]: row[3:] for row in months[7:]},
                         {"VN_EXPORT_RICE_M": [None, 400, None], "VN_EXPORT_TEA_M": [10, 12.5, 11]})
        self.assertEqual(book["Theo quý"]["D9"].value, "Q3 2025")
        self.assertEqual(book["Theo năm"]["D9"].value, 2024)
        days = [[cell.value for cell in row] for row in book["Theo ngày"]][3:-5]
        self.assertEqual(days[6:], [["Mã", "FX_USDVND_D", "FX_USDVND_CENTRAL_D"], [datetime(2026, 1, 2), 26295, None], [datetime(2026, 1, 5), 26269, 25100]])

    def test_overview_compares_with_last_year(self):
        rows = {row[2].value: row for row in self.build()["Tổng quan"].iter_rows() if row[2].value in SERIES}
        tea = rows["VN_EXPORT_TEA_M"]
        self.assertEqual([tea[3].value, tea[4].value, tea[5].value, tea[6].value], ["01/2026", 11, "02/2025", 12.5])
        self.assertAlmostEqual(tea[7].value, 0.1)
        self.assertIsNone(rows["VN_GDP_YOY_Q"][7].value)
        earlier = [("VN_GDP_YOY_Q", "2024-09-30", 7.43), ("FX_USDVND_D", "2025-01-03", 25000.0)]
        book = self.build(history=earlier)
        rows = {row[2].value: row for row in book["Tổng quan"].iter_rows() if row[2].value in SERIES}
        self.assertAlmostEqual(rows["VN_GDP_YOY_Q"][7].value, 0.82)  # a rate: points, not growth
        self.assertAlmostEqual(rows["FX_USDVND_D"][7].value, 26269 / 25000 - 1)
        self.assertEqual(book["Theo quý"].max_column, 4)  # the earlier quarter is only for comparing

    def test_charts(self):
        rows = [("VN_EXPORT_TEA_M", f"2025-{month:02d}-28", float(month)) for month in range(1, 9)]
        book = self.build(rows)
        self.assertEqual(len(book["Biểu đồ"]._charts), 1)
        self.assertEqual(book["Biểu đồ"]._charts[0].series[0].val.numRef.f, "'Theo tháng'!$D$11:$K$11")

    def test_groups_have_names_and_files_name_no_source(self):
        self.assertEqual({series.group for series in SERIES.values()} - set(GROUP_NAMES), set())
        text = " ".join(str(cell.value) for sheet in self.build() for row in sheet for cell in row)
        self.assertNotIn("Nguồn", text)


if __name__ == "__main__":
    unittest.main()
