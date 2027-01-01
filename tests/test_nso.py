import io
from pathlib import Path
import sys
import unittest

from openpyxl import Workbook

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts/fetch")]

import nso  # noqa: E402
from backend.services.macro_series import SERIES  # noqa: E402


def label(start):
    """A row name that begins the way ``start`` says."""
    return start.split("|")[0].replace("(", "").replace(")", "").replace("-", " ").strip() + " x"


def industries(first):
    return [["Toàn ngành công nghiệp", 101.0, 99.0, 102.0, 103.0]] + [
        [label(start), first + index, 90.0, 110.0 + index, 105.0] for index, (_, start) in enumerate(nso.INDUSTRY_ROWS)]


def items():
    rows = [["CHỈ SỐ GIÁ TIÊU DÙNG", None, None, 108.0, 105.0, 104.0, 100.5]]
    for index, (_, start, *_) in enumerate(nso.ITEM_ROWS):
        name = "Hàng hóa và dịch vụ khác" if start.startswith("(hang") else label(start)
        rows.append([None, name, None, 107.0, 101.0 + index, 102.0, 100.1])
    return rows


CPI_HEAD = [["31. Chỉ số giá tiêu dùng"], [None, None, None, "Tháng 9 năm 2026 so với:"],
            [None, None, None, "Kỳ gốc", "Tháng 9", "Tháng 12", "Tháng 8"], [None, None, None, 2024, "năm ", "năm ", "năm "],
            [None, None, None, None, 2025, 2025, 2026]]
IIP_HEAD = [["8. Chỉ số sản xuất công nghiệp"], [None, "Sơ bộ tháng 8", "Ước tính tháng 9", "Ước tính tháng 9", "Ước tính 9 tháng"],
            [None, *["năm 2026"] * 4], [None, *["so với"] * 4], [None, "cùng kỳ", "tháng ", "cùng kỳ", "cùng kỳ "],
            [None, "năm trước", "trước", "năm trước", "năm trước"]]


def gdp(title, percent, shares):
    head = [[title], [None, None, "Sơ bộ", "Ước tính", "Cộng dồn", percent], [None, None, "quý II", "quý III ", "9 tháng", "Quý II", "Quý III", "9 tháng "],
            [None, None, *["năm"] * 6], [None, None, *[2026] * 6]]
    return head + [["TỔNG SỐ", None, 900.0, 1000.0, 2800.0, *shares]] + [
        [None, label(start), 10.0 + index, 20.0 + index, 50.0, *shares] for index, (_, start) in enumerate(nso.SECTOR_ROWS)]



VISITORS = [["42. Khách quốc tế đến Việt Nam(*)"], [None, None, "Tháng 8", "Tháng 9", "9 tháng", "Tháng 9 năm"], [None, None, "năm", "năm", "năm", "2026 so với"],
            [None, None, 2026, 2026, 2026, "cùng kỳ năm trước (%)"], ["TỔNG SỐ", None, 90000, 91000, 800000, 110.0]] + [
    [None, name, 1000 + index, 2000 + index, 9000, 105.0] for index, name in enumerate((
        "Đường không", "Đường biển", "Đường bộ", "Châu Á", "CHND Trung Hoa", "Hàn Quốc", "Nhật Bản", "Đài Loan", "Ma-lai-xi-a", "Thái Lan", "Xin-ga-po",
        "Phi-li-pin", "Cam-pu-chia", "In-đô-nê-xi-a", "Lào", "Ấn Độ", "Một số nước khác ", "Châu Mỹ", "Hoa Kỳ", "Ca-na-đa",
        "Một số nước khác thuộc châu Mỹ", "Châu Âu", "Liên bang Nga", "Vương quốc Anh", "Pháp", "Đức", "Tây Ban Nha", "Hà Lan", "I-ta-li-a",
        "Thụy Điển", "Đan Mạch", "Thụy Sỹ", "Bỉ", "Na Uy", "Châu Úc", "Ôx-trây-li-a", "Niu-di-lân", "Châu Phi"))]


def transport(title):
    names = ["Trong nước", "Ngoài nước", "Đường sắt", "Đường biển", "Đường thủy nội địa", "Đường bộ", "Hàng không"]
    head = [[title], [None, "Ước tính", "Ước tính", "Tháng 9 năm"], [None, "tháng 9", "9 tháng", "2026 so với"], [None, "năm", "năm", "tháng trước"],
            [None, 2026, 2026, "(%)"]]
    return head + [["I. Vận chuyển (Nghìn HK)", 1.0, 2.0, 101.0], *[[name, 1.0, 2.0, 101.0] for name in names],
                   ["II. Luân chuyển (Triệu HK.km)", 70.0, 600.0, 101.0], *[[name, 10.0 + index, 90.0, 101.0] for index, name in enumerate(names)]]


INVESTMENT = [["20. Vốn đầu tư thực hiện toàn xã hội theo giá hiện hành"], [None, "Sơ bộ", "Ước tính", "Ước tính", "So với cùng kỳ năm trước (%)"],
              [None, "Quý II", "Quý III", "9 tháng", "Quý II", "Quý III", "9 tháng"], [None, *["năm"] * 6], [None, *[2026] * 6],
              ["TỔNG SỐ", 70.0, 77.0, 210.0, 115.0, 116.0, 117.0], ["Phân theo nguồn vốn"], *[
    [name, 10.0, 11.0, 30.0, 115.0, 116.0, 117.0] for name in (
        "Vốn đầu tư thuộc ngân sách Nhà nước", "Vốn tín dụng đầu tư theo kế hoạch NN", "Vốn vay từ các nguồn khác \n(của khu vực Nhà nước)",
        "Vốn đầu tư của doanh nghiệp Nhà nước\n(Vốn tự có)", "Vốn đầu tư của dân cư và tư nhân", "Vốn đầu tư trực tiếp nước ngoài", "Vốn huy động khác")]]
PARTNERS = [["Kim ngạch xuất nhập khẩu"], ["Khối nước, nước", "", "Tháng 01", "", "Tháng 2", "", "2 Tháng", ""],
            ["", "", *["Xuất khẩu", "Nhập khẩu"] * 3], ["EU", "", 5000.0, 1000.0, 4000.0, 900.0, 9000.0, 1900.0],
            ["ASEAN", "", "", "", 3000.0, 800.0, 3000.0, 800.0], *[
    ["", name, 2000.0, 700.0, 1000.0, 600.0, 3000.0, 1300.0] for name in (
        "Mi-an-ma", "Ấn Độ", "Đài Loan", "Hàn Quốc", "Mỹ", "Đặc khu HC Hồng Công (TQ)", "Nhật Bản", "CHND Trung Hoa")]]


def book(**sheets):
    workbook = Workbook()
    workbook.remove(workbook.active)
    for title, rows in sheets.items():
        sheet = workbook.create_sheet(title)
        for row in rows:
            sheet.append(row)
    target = io.BytesIO()
    workbook.save(target)
    return target.getvalue()


PRODUCTS = [["10. Một số sản phẩm chủ yếu của ngành công nghiệp"], [None, "Đơn vị", "Sơ bộ", "Ước tính", "Ước tính", "So với cùng kỳ năm trước (%)"],
            [None, "tính", "tháng 8", "tháng 9", "9 tháng", "Tháng 9", "9 tháng"], [None, None, *["năm 2026"] * 5],
            ["Than đá (than sạch)", "Nghìn tấn", 3000.0, 3100.0, 30000.0, 101.0, 102.0], ["Dầu mỏ thô khai thác", '"', 721.0, 707.0, 6663.0, 101.0, 102.0],
            ["Điện sản xuất", "Tỷ kwh", 30.5, 29.5, 253.0, 101.0, 102.0]]
LABOUR = [["44. Một số chỉ tiêu về lao động, việc làm"], [None, "Sơ bộ", "Ước tính", "Ước tính"], [None, "Quý II", "quý III", "9 tháng"], [None, *["năm"] * 3],
          [None, *[2026] * 3], ["Lực lượng lao động từ 15 tuổi trở lên \n(Nghìn người)", 53787.5, 54065.9, 53821.8], ["Lao động có việc làm (Nghìn người)", 52682.0, 52974.3, 52722.7]]
RETAIL = """<p>Tổng mức bán lẻ hàng hóa và doanh thu dịch vụ tiêu dùng theo giá hiện hành tháng Chín ước đạt 700,1 nghìn tỷ đồng, tăng 13,0%.
Tính chung chín tháng, tổng mức bán lẻ hàng hóa và doanh thu dịch vụ tiêu dùng theo giá hiện hành ước đạt 5.925,7 nghìn tỷ đồng, tăng 13,4%&nbsp;so với
cùng kỳ năm trước, nếu loại trừ yếu tố giá tăng 7,8% (năm 2025 tăng 7,2%).</p><p>Doanh thu hoạt động viễn thông tăng 6,8%, nếu loại trừ yếu tố giá tăng 6,9%.</p>"""


def budget(columns):
    """The table of investment from the state budget, with (wording, figure) for each column."""
    return [["21. Vốn đầu tư thực hiện từ nguồn ngân sách Nhà nước"], [None, *[head for head, _ in columns]], ["TỔNG SỐ", *[value for _, value in columns]]]


class ReportTests(unittest.TestCase):
    def setUp(self):
        self.sheets = {
            "1.GDP-HH": gdp("1. Tổng sản phẩm trong nước theo giá hiện hành", "Cơ cấu (%)", (100, 100, 100)),
            "2.GDP-SS": gdp("2. Tổng sản phẩm trong nước theo giá so sánh 2020", "So với cùng kỳ năm trước (%)", (104.0, 105.0, 106.0)),
            "8.IIPthang": IIP_HEAD + industries(95.0), "9.IIPquy": [["not read"]], "31.CPI": [list(row) for row in CPI_HEAD] + items(),
            "38.Van tai HK": transport("38. Vận tải hành khách"), "39.Van tai HK quy": [["39. Vận tải hành khách các quý năm 2026"]],
            "40. VT HH": transport("40. Vận tải hàng hoá"), "42.Du lich ": VISITORS, "43.Du lich quý": [["43. Khách quốc tế đến Việt Nam các quý năm 2026"]],
            "20.VĐT": INVESTMENT, "21.VĐT": budget([("Sơ bộ tháng 8 năm 2026", 105.0), ("Ước tính tháng 9 năm 2026", 114.0), ("Ước tính 9 tháng năm 2026", 662.0), ("9 tháng năm 2026 so với kế hoạch", 59.9)]),
            "22.VĐT quý": [["22. Vốn đầu tư thực hiện từ nguồn ngân sách Nhà nước các quý"]],
            "10.SPCNthang": PRODUCTS, "11.SPCNquy": [["11. Một số sản phẩm chủ yếu của ngành công nghiệp các quý năm 2026"]], "44. LĐ, VL": LABOUR,
        }

    def test_quarter_report(self):
        points = nso.read_report(book(**self.sheets), RETAIL)
        self.assertEqual(points["NSO:VN_ELEC_OUTPUT", "2026-08-31"], 30500.0)
        self.assertAlmostEqual(points["NSO:VN_OIL_OUTPUT", "2026-09-30"], 172.743667)
        self.assertEqual(points["NSO:VN_STATE_INVEST_YTD", "2026-09-30"], 662.0)
        self.assertAlmostEqual(points["NSO:VN_UNEMPLOYED", "2026-09-30"], 1.0916)
        self.assertEqual(points["NSO:VN_RETAIL_REAL_YTD", "2026-09-30"], 7.8)
        self.assertEqual(points["NSO:VN_GDP_TOTAL_VND", "2026-09-30"], 1000.0)
        self.assertEqual(points["NSO:VN_GDP_AGRI_VND", "2026-06-30"], 10.0)
        self.assertEqual(points["NSO:VN_GDP_TAX_YOY", "2026-06-30"], 4.0)
        self.assertEqual(points["NSO:VN_GDP_TAX_YOY", "2026-09-30"], 5.0)
        self.assertEqual(points["NSO:VN_GDP_TAX_YTD", "2026-09-30"], 6.0)
        # The month before is revised; the change against the month before is not read.
        self.assertEqual(points["NSO:VN_IIP_MINING_YOY", "2026-08-31"], -5.0)
        self.assertEqual(points["NSO:VN_IIP_COAL_YOY", "2026-09-30"], 11.0)
        self.assertEqual(points["NSO:VN_IIP_COAL_YTD", "2026-09-30"], 5.0)
        self.assertEqual(points["NSO:VN_CPI_GRAINS_YOY", "2026-09-30"], 2.0)
        self.assertEqual(points["NSO:VN_CPI_GRAINS_WEIGHT", "2026-09-30"], 4.15)
        # The month before comes with visitors; only ton- and passenger-kilometres are read of transport.
        self.assertEqual(points["NSO:VN_TOURISTS_AIR", "2026-08-31"], 1.0)
        self.assertEqual(points["NSO:VN_TOURISTS_LA", "2026-09-30"], 2.014)
        self.assertEqual(points["NSO:VN_TOURISTS_AU", "2026-09-30"], 2.035)
        self.assertEqual(points["NSO:VN_PASSENGERS_TOTAL", "2026-09-30"], 70.0)
        self.assertEqual(points["NSO:VN_FREIGHT_AIR", "2026-09-30"], 16.0)
        self.assertEqual(points["NSO:VN_INVEST_FDI", "2026-06-30"], 10000.0)
        self.assertEqual(points["NSO:VN_INVEST_FDI", "2026-09-30"], 11000.0)
        points |= nso.read_partners(PARTNERS, 2026)
        self.assertEqual({symbol for symbol, _ in points}, set(nso.SYMBOLS))

    def test_state_budget_since_january(self):
        for columns, day, value in (
            ([("Kế hoạch năm 2026", 890.0), ("Ước tính tháng 01 năm 2026", 43.0)], "2026-01-31", 43.0),
            ([("Thực hiện tháng 01 năm 2026", 44.0), ("Ước tính tháng 02 năm 2026", 40.0), ("Ước tính 2 tháng năm 2026", 84.0)], "2026-02-28", 84.0),
            ([("Ước tính tháng 3 năm 2026", 48.0), ("Ước tính quý I năm 2026", 133.0)], "2026-03-31", 133.0),
            ([("Ước tính tháng 12 năm 2025", 111.0), ("Năm 2025", 850.0), ("Năm 2025 so với năm 2024", 126.0)], "2025-12-31", 850.0),
        ):
            self.assertEqual(nso.read_state_budget(budget(columns)), {("NSO:VN_STATE_INVEST_YTD", day): value})

    def test_a_changed_extra_table_does_not_hold_back_the_report(self):
        self.sheets["10.SPCNthang"] = PRODUCTS[:-1] + [["Điện sản xuất", "Triệu kwh", 30500.0, 29500.0]]
        with self.assertLogs(nso.LOGGER, "WARNING"):
            points = nso.read_report(book(**self.sheets), "<p>no figure</p>")
        self.assertNotIn(("NSO:VN_ELEC_OUTPUT", "2026-09-30"), points)
        self.assertIn(("NSO:VN_IIP_COAL_YOY", "2026-09-30"), points)

    def test_partners(self):
        points = nso.read_partners(PARTNERS, 2026)
        self.assertEqual((points["NSO:VN_EXP_US", "2026-01-31"], points["NSO:VN_IMP_US", "2026-02-28"]), (2.0, 0.6))
        self.assertNotIn(("NSO:VN_EXP_ASEAN", "2026-01-31"), points)  # left empty in some years
        self.assertEqual({day for _, day in points}, {"2026-01-31", "2026-02-28"})  # not the total since January
        with self.assertRaises(ValueError):
            nso.read_partners(PARTNERS[:-1], 2026)

    def test_investment_must_add_up(self):
        rows = [list(row) for row in INVESTMENT]
        rows[-1][1] = 50.0
        with self.assertRaises(ValueError):
            nso.read_investment(rows)

    def test_first_quarter_report(self):
        rows = [["1. Tổng sản phẩm trong nước ước tính quý I năm 2026"], [None, None, "Theo giá hiện hành", None, None, "Theo giá so sánh 2020"],
                [None, None, "Tổng số", "Cơ cấu", None, "Tổng số", "Tốc độ tăng"], [None, None, "(Tỷ đồng)", "(%)", None, "(Tỷ đồng)", "so với quý I"],
                [None, None, None, None, None, None, "năm 2025 (%)"], ["TỔNG SỐ", None, 300.0, 100, None, 250.0, 7.8]]
        rows += [[None, label(start), 10.0, 1.0, None, 9.0, 3.5] for _, start in nso.SECTOR_ROWS]
        points = nso.read_gdp([rows])
        self.assertEqual(points["NSO:VN_GDP_AGRI_VND", "2026-03-31"], 10.0)
        self.assertEqual(points["NSO:VN_GDP_AGRI_YOY", "2026-03-31"], 3.5)
        self.assertEqual(points["NSO:VN_GDP_AGRI_YTD", "2026-03-31"], 3.5)

    def test_changed_tables_are_refused(self):
        del self.sheets["8.IIPthang"][10]
        with self.assertRaises(ValueError):
            nso.read_report(book(**self.sheets))

    def test_unknown_basket_is_refused(self):
        self.sheets["31.CPI"][3][3] = 2029
        with self.assertRaises(ValueError):
            nso.read_report(book(**self.sheets))

    def test_weights_add_up(self):
        parts = {"GRAINS", "FOODSTUFF", "EATING_OUT", "HEALTH_SERVICES", "SCHOOLING"}
        for weights in nso.WEIGHTS.values():
            self.assertAlmostEqual(sum(value for code, value in weights.items() if code not in parts), 100)

    def test_every_series_is_used(self):
        used = {symbol for series in SERIES.values() for symbol, _ in series.sources if symbol.startswith("NSO:")}
        self.assertEqual(used, set(nso.SYMBOLS))


if __name__ == "__main__":
    unittest.main()
