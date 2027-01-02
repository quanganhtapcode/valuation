# Bộ mã vĩ mô chuẩn

Mỗi chỉ tiêu có một mã, một kỳ, một đơn vị. Trang Vĩ mô (tab Việt Nam), trang Master, trang tải dữ liệu và `data/standard/market.sqlite` dùng chung bộ này. Riêng tab Thế giới hiển thị giá trực tiếp của Yahoo nên vẫn dùng mã Yahoo.

## Cách đọc mã

`KHU VỰC _ CHỈ TIÊU _ [CHI TIẾT] _ [CÁCH ĐO] _ TẦN SUẤT`

Ví dụ `VN_CPI_FOOD_YOY_M`: Việt Nam, CPI, thực phẩm, so với cùng kỳ năm trước, theo tháng.

- **Khu vực**: mã nước hai chữ (`VN`, `US`, `CN`…), `EU`, `ASEAN`, `WORLD` (thế giới và hàng hóa), `FX` (tỷ giá).
- **Chi tiết**: ngành, mặt hàng, nước, kỳ hạn (`3M`, `10Y`) hoặc đồng tiền. Số tổng thì không có phần này: `VN_EXPORT_M` là tổng xuất khẩu, `VN_EXPORT_RICE_M` là gạo.
- **Cách đo**: không có nghĩa là giá trị theo đơn vị của chỉ tiêu. Có thì là một trong bảng dưới.
- **Tần suất**: `D` ngày hoặc không đều, `M` tháng, `Q` quý, `Y` năm. Mọi mã đều có. Số tháng, quý, năm ghi vào ngày cuối kỳ.

| Cách đo | Nghĩa |
|---|---|
| `YTD_YOY` | lũy kế từ đầu năm so với cùng kỳ năm trước |
| `AVG_YOY` | bình quân từ đầu năm so với cùng kỳ năm trước |
| `YOY` | so với cùng kỳ năm trước |
| `QOQ` | so với quý trước |
| `MOM` | so với tháng trước |
| `VS_DEC` | so với cuối tháng 12 năm trước |
| `YTD` | số cộng dồn từ đầu năm |
| `PCT_GDP` | so với GDP |
| `PCT_GNI` | so với GNI |
| `SHARE` | tỷ trọng |
| `WEIGHT` | quyền số |
| `INDEX` | chỉ số |

Mã chỉ gồm chữ hoa, số và gạch dưới, dài tối đa 32 ký tự (giới hạn tên biến của Stata).

## Các bảng trong `macro_history.sqlite`

| Bảng | Nội dung |
|---|---|
| `macro_catalog` | Mỗi mã một dòng: nhóm, tần suất, tên và đơn vị (Việt, Anh), nguồn, tình trạng (`active` còn cập nhật, `ended` đã ngừng), kỳ đầu, kỳ cuối, số quan sát, lần lấy gần nhất, mã cũ |
| `macro_series` | Số liệu: `symbol, date, value, source` |
| `macro_sources` | Mỗi nguồn của mỗi mã một dòng: thứ tự ưu tiên, mã tại nguồn, hệ số nhân về đơn vị chuẩn, script cập nhật, số quan sát đã dùng, kỳ cuối tại nguồn |
| `macro_raw` | Số gốc, giữ nguyên mã và đơn vị của từng nguồn. Không dùng để phân tích trực tiếp |
| `macro_fetch_status` | Lần gần nhất mỗi nguồn trả số |

```sql
SELECT s.date, s.value, c.unit_vi, s.source
FROM macro_series s JOIN macro_catalog c USING (symbol)
WHERE symbol = 'VN_CPI_YOY_M' ORDER BY s.date DESC LIMIT 12;

-- Lấy số mới của một mã từ đâu, bằng script nào
SELECT priority, source, source_symbol, factor, script, source_last_date, fetched_at
FROM macro_sources WHERE symbol = 'VN_CPI_YOY_M' ORDER BY priority;
```

## Cập nhật và thêm chỉ tiêu

| Script | Nguồn | Lịch |
|---|---|---|
| `scripts/fetch/macro_history.py` | Yahoo Finance | 01:30 hằng ngày |
| `scripts/fetch/fireant_macro.py` | FireAnt | 07:00 hằng ngày |
| `scripts/fetch/vietnam_macro.py` | TradingView, AriStock, Algolab, ECB, World Bank, Cục Thống kê, chuỗi tự tính; chép FireAnt sang | 08:00 hằng ngày |
| `scripts/fetch/ssi_history.py` | Tệp vĩ mô của SSI Research | Chạy tay khi có tệp mới |

Ba bảng chuẩn được dựng lại từ `macro_raw` sau mỗi lần chạy (trừ job FireAnt). Dựng lại bằng tay: `.venv/bin/python scripts/fetch/macro_standard.py`.

Các trang AriStock còn lại nằm trong `backend/services/macro_aristock.py`: `LINES` là chỉ tiêu chỉ AriStock có, `BACKUPS` là trang trùng với mã đã có nên chỉ làm nguồn cuối cùng, `SKIPPED` là trang không lấy và lý do. Giá theo ngày tải hằng ngày; số tháng, quý, năm, OMO theo kỳ hạn và nguồn dự phòng tải 4 ngày một lần. Trang công khai chỉ có tối đa khoảng 360 điểm, nhiều trang chỉ 60 điểm, nên lịch sử dài thêm sau mỗi lần chạy. Hàng hóa giao dịch ở sàn Trung Quốc có đuôi `_CN` và tính bằng nhân dân tệ. Chỉ tiêu `IMF` có năm cuối là dự báo.

Thêm chỉ tiêu: khai báo mã tại nguồn trong `backend/services/macro_names.py`, rồi thêm một dòng vào `backend/services/macro_series.py`. Mã sai quy ước bị từ chối ngay khi nạp.

## Mã cũ

`config/macro_renamed.csv` ghi mã trước tháng 1/2027 và mã hiện tại. Trang tải dữ liệu và `/api/market/macro/history` vẫn nhận mã cũ, nhưng kết quả trả về mang mã mới. Cột giá trị trong bản tải thô đổi tên từ `close` thành `value`. Phần đầu sau `NSO:`, `SSI:`, `CALC:` trong `macro_raw` là mã của nguồn nên giữ nguyên.
