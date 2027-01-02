"""Export the field dictionary and audit rows from a completed standard snapshot."""
from contextlib import closing
import os
from tempfile import TemporaryDirectory
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from backend.routes.market_exports import safe_cell
from backend.db import open_readonly
from scripts.build_standard_data import OUTPUT


def sheet(book, title, headers, widths, rows):
    ws = book.create_sheet(title)
    ws.freeze_panes = "B2"
    ws.sheet_view.showGridLines = False
    ws.append(headers)
    for letter, width in enumerate(widths, 1):
        ws.column_dimensions[get_column_letter(letter)].width = width
    for row in rows:
        ws.append([safe_cell(v) for v in row])
    ws.auto_filter.ref = ws.dimensions
    ws.row_dimensions[1].height = 27
    for i, row in enumerate(ws.rows, 1):
        for cell in row:
            if i == 1:
                cell.font = Font(bold=True, color="FFFFFF")
                cell.fill = PatternFill("solid", fgColor="115E59")
                cell.alignment = Alignment(vertical="center")
            elif i % 2 == 0:
                cell.fill = PatternFill("solid", fgColor="EDF6F5")


def main():
    book = Workbook()
    book.remove(book.active)
    with closing(open_readonly(OUTPUT)) as db:
        sheet(book, "Danh mục", ["Bảng chuẩn", "Nguồn SQLite", "Số dòng", "Sao chép lúc (UTC)"],
              [32, 40, 16, 40], db.execute("SELECT * FROM inventory ORDER BY dataset"))
        sheet(book, "Quy ước", ["Tên", "Cách đọc"], [28, 110], [
            ("symbol", "Mã viết hoa, bỏ khoảng trắng ở hai đầu."),
            ("exchange", "HSX được ghi là HOSE. source_listing_code lưu mã nguồn của hồ sơ."),
            ("_vnd", "Đơn vị đồng Việt Nam, không chia cho nghìn hoặc tỷ."),
            ("_points", "Điểm chỉ số thị trường."),
            ("_pct", "Đơn vị phần trăm. 0,5 nghĩa là 0,5%. P/E và P/B giữ nguyên số lần."),
            ("Mã vĩ mô", "KHU VỰC_CHỈ TIÊU_CHI TIẾT_CÁCH ĐO_TẦN SUẤT, ví dụ VN_CPI_FOOD_YOY_M. Chữ cuối: D ngày, M tháng, Q quý, Y năm. Xem docs/macro-codes.md."),
            ("period", "year là năm, quarter là quý. Chỉ quarter từ 1 đến 4 mới là quý."),
            ("Ô trống", "Thiếu dữ liệu hoặc không áp dụng. Không thay bằng số 0."),
            ("outside_range", "Đỉnh thấp hơn đáy hoặc giá mở cửa, đóng cửa nằm ngoài biên độ của dòng."),
            ("missing_ohlc", "Thiếu ít nhất một giá mở cửa, cao nhất, thấp nhất hoặc đóng cửa."),
            ("price_issues", "Giữ nguyên số nguồn. Dùng valid_stock_prices nếu cần loại dòng bị gắn cờ."),
            ("Chỉ tiêu", "Đối chiếu cả section và field. Không tự suy diễn đơn vị của từng mã báo cáo."),
        ])
        sheet(book, "Từ điển cột", ["Bảng chuẩn", "Tên cột", "Kiểu", "Bảng nguồn", "Biểu thức SQLite"],
              [32, 38, 14, 32, 86], db.execute("SELECT dataset, field, data_type, source_table, source_expression FROM field_dictionary ORDER BY dataset, rowid"))
        frequency = "CASE frequency WHEN 'D' THEN 'Ngày hoặc bất kỳ' WHEN 'M' THEN 'Tháng' WHEN 'Q' THEN 'Quý' WHEN 'Y' THEN 'Năm' END"
        sheet(book, "Vĩ mô", ["Mã", "Nhóm", "Tần suất", "Tên tiếng Việt", "Tên tiếng Anh", "Đơn vị", "Đơn vị tiếng Anh", "Nguồn",
                               "Kỳ đầu", "Kỳ cuối", "Số quan sát", "Tình trạng", "Lấy lúc (UTC)", "Mã cũ"],
              [36, 44, 20, 72, 72, 24, 28, 34, 16, 16, 17, 16, 24, 44], db.execute(f"""
                  SELECT symbol, group_vi, {frequency}, name_vi, name_en, unit_vi, unit_en, source, first_date, last_date, point_count,
                         CASE status WHEN 'ended' THEN 'Đã ngừng' ELSE 'Đang cập nhật' END, substr(fetched_at_utc, 1, 19), old_symbol
                  FROM macro_catalog ORDER BY group_id, symbol"""))
        sheet(book, "Nguồn vĩ mô", ["Mã", "Thứ tự ưu tiên", "Nguồn", "Mã tại nguồn", "Hệ số nhân", "Script cập nhật",
                                     "Số quan sát đã dùng", "Kỳ cuối tại nguồn", "Lấy lúc (UTC)"],
              [36, 18, 28, 46, 14, 36, 22, 20, 24], db.execute("""
                  SELECT symbol, priority, source, source_symbol, factor, script, point_count, source_last_date, substr(fetched_at_utc, 1, 19)
                  FROM macro_sources ORDER BY symbol, priority"""))
        sheet(book, "Chỉ tiêu", ["Nhóm báo cáo", "Mã", "Tên tiếng Việt", "Tên tiếng Anh", "Nguồn nhãn"],
              [24, 16, 72, 70, 27], db.execute("""
                  SELECT section, field, title_vi, title_en, label_source
                  FROM statement_metrics ORDER BY section, field"""))
        sheet(book, "Thiếu nhãn", ["Nhóm báo cáo", "Mã chưa có nhãn"], [28, 24],
              db.execute("SELECT * FROM missing_labels ORDER BY section, field"))
        sheet(book, "Đối chiếu sàn", ["Mã", "Hồ sơ gốc", "Sàn niêm yết"], [16, 22, 24],
              db.execute("""SELECT c.symbol,c.source_listing_code,s.exchange FROM companies c
                    JOIN screener s USING(symbol) WHERE c.source_listing_code IS NOT s.exchange ORDER BY 1"""))
        sheet(book, "Giá cần đối soát", ["Mã", "Ngày", "Mở cửa", "Cao nhất", "Thấp nhất", "Đóng cửa",
              "Khối lượng", "Lý do"], [12, 17, 16, 16, 16, 16, 18, 24],
              db.execute("SELECT * FROM price_issues ORDER BY symbol, date"))
    with TemporaryDirectory(dir=OUTPUT.parent) as tmp:
        path = Path(tmp) / "data_dictionary.xlsx"
        book.save(path)
        os.replace(path, OUTPUT.with_name(path.name))


if __name__ == "__main__":
    main()
