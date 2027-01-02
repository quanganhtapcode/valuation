# Dữ liệu chuẩn hóa cho phân tích

Bản phân tích nằm ở `data/standard/market.sqlite`. Tệp `data/standard/data_dictionary.xlsx` gồm danh mục, quy ước, từ điển cột, nhãn chỉ tiêu, các mã còn thiếu nhãn, đối chiếu sàn và danh sách giá cần kiểm tra. Hai tệp được tạo cục bộ và nằm ngoài Git.

## Cập nhật

Chạy từ thư mục gốc sau khi các tác vụ nạp dữ liệu hoàn tất. Dùng môi trường Python của dự án và SQLite từ 3.37 trở lên để hỗ trợ bảng STRICT.

```bash
.venv/bin/python -m scripts.build_standard_data &&
.venv/bin/python -m scripts.export_data_dictionary
```

Lệnh đầu đọc từng SQLite nguồn ở chế độ chỉ đọc. Mỗi nguồn có giao dịch đọc riêng nên thời điểm giữa các nguồn có thể khác nhau. `inventory.copied_at_utc` ghi thời điểm sao chép. Xem ngày giao dịch, kỳ báo cáo và thời điểm lấy dữ liệu để biết độ mới của từng bảng. Bản phân tích được thay thế sau khi kiểm tra số dòng, kiểu dữ liệu, các khóa nghiệp vụ đã khai báo, kỳ báo cáo, ngày, mã sàn và SQLite quick_check. Nếu bước tạo SQLite thất bại, bản trước vẫn còn. Bản Excel được xuất ở bước riêng.

Bộ này gồm 12 nhóm dữ liệu thị trường có trong danh mục tải xuống, báo cáo tài chính, chỉ tiêu, cổ đông và nguồn gốc số liệu. Các bảng quản trị, nhật ký, cache AI, bản sao dự phòng và JSON gốc không thuộc bộ phân tích. Các ứng dụng đang đọc kho gốc tiếp tục dùng kho đó.

## Quy ước

| Trường | Ý nghĩa |
|---|---|
| `symbol` | Mã viết hoa, bỏ khoảng trắng hai đầu. Mã ngành và mã doanh nghiệp vẫn là chuỗi. |
| `exchange` | Chuẩn hóa HSX thành HOSE. Trong `companies`, ưu tiên sàn của mã đang giao dịch theo `security_master`. Mã hồ sơ ban đầu nằm ở `source_listing_code`. |
| `date` | Ngày giao dịch theo dạng YYYY-MM-DD. Không chuyển ngày phiên sang múi giờ khác. |
| `published_date` | Ngày công bố. Đưa ngày giữ chỗ 1753-01-01 của cổ đông và 1970-01-01 của báo cáo về NULL trong bản phân tích. |
| `*_utc` | Mốc thời gian có thông tin UTC. `source_created_at` và `source_updated_at` giữ nguyên giờ nguồn khi chưa có múi giờ. |
| `*_vnd`, `*_points` | Đồng Việt Nam và điểm chỉ số. Số vĩ mô giữ đơn vị riêng của từng mã, ghi trong `macro_catalog`; mã theo [macro-codes.md](macro-codes.md). |
| `*_pct` | 1 là 1%. Tỷ lệ từ thống kê Vietcap, chỉ số, độ rộng và cổ đông nhân 100. Bộ lọc đã là phần trăm. CIR hiển thị trị tuyệt đối. P/E, P/B và hệ số thanh khoản giữ nguyên số lần. |
| `period`, `year`, `quarter` | Kỳ `year` có quý NULL, kỳ `quarter` có quý 1–4. Mã kỳ 5 của thống kê và mã 0 của báo cáo năm cùng quy về kỳ năm. |
| `quality_status` | Trạng thái OHLCV của từng dòng giá cổ phiếu. Dùng `valid_stock_prices` khi cần chuỗi đã lọc và `price_issues` để xem ngoại lệ. Không nội suy phiên thiếu, không sửa biên giá và không tự điều chỉnh chia tách. |

Số 0 khác với NULL. Tra mã báo cáo bằng cặp `section` và `field` trong `statement_metrics`. Bảng này dùng nhãn gốc trước, bổ sung nhãn theo `config/vci_field_codes.json` khi có căn cứ. Xem `missing_labels` cho các mã chưa có tên. `field_dictionary` lưu kiểu, bảng nguồn và biểu thức chuyển đổi. Trong `stock_metrics_provenance`, `source_field` giữ mã cũ, `field` dùng tên mới. Dùng toán tử `IS` khi nối cột quý có NULL.

```sql
SELECT symbol, date, close_vnd, volume
FROM valid_stock_prices WHERE symbol = 'FPT'
ORDER BY date DESC LIMIT 20;

SELECT r.symbol, r.year, r.roe_pct, p.data_source
FROM stats_financial_history AS r
LEFT JOIN stock_metrics_provenance AS p
  ON p.symbol = r.symbol AND p.year = r.year
 AND p.period = r.period AND p.quarter IS r.quarter
 AND p.field = 'roe_pct'
WHERE r.symbol = 'FPT' AND r.period = 'year'
ORDER BY r.year DESC;
```

## Tải qua ứng dụng

Trang tải dữ liệu thị trường cho chọn cấu trúc chuẩn hóa hoặc gốc. `GET /api/exports/catalog` trả cả `columns` và `standard_columns`. Với `GET /api/exports/market`, truyền `layout=standard` để áp dụng trực tiếp quy tắc chuẩn lên dữ liệu hiện hành. Bỏ tham số hoặc dùng `layout=raw` để giữ cấu trúc cũ. Ví dụ `/api/exports/market?dataset=stock-prices&symbols=FPT&format=csv&layout=standard`. Dữ liệu tải trực tiếp có thể mới hơn bản SQLite phân tích.

## Đồng bộ trên VPS

Cron chạy `python -m scripts.sync_standard_data` vào phút 12 và 42 mỗi giờ, dùng flock để tránh chạy chồng. Tác vụ kiểm tra thời gian sửa tệp SQLite và WAL, cập nhật các bảng của từng nguồn đã thay đổi trong cùng một giao dịch (công ty và screener đi chung một giao dịch vì được đối chiếu sàn với nhau) và xuất lại Excel khi cần. Nếu kiểm tra thất bại, giao dịch của nguồn đó được hoàn tác. Khi đổi cấu trúc cột hoặc quy tắc chuyển đổi, chạy lại hai lệnh tạo bản đầy đủ ở trên. Trang tải dữ liệu áp dụng quy tắc ngay khi đọc nguồn.
