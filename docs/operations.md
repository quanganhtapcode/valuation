# Vận hành

Ghi chú triển khai và vận hành trên VPS. Giới thiệu dự án nằm ở [README](../README.md).

## Kiến trúc

- Frontend: Next.js, React và TypeScript trong `frontend-next/`; triển khai riêng trên Vercel.
- Backend: Flask, Gunicorn/gevent và SQLite trên VPS tại `/var/www/valuation`.
- HTTP: trên production, trình duyệt gọi trực tiếp `https://trading-api.quanganh.org/v1/valuation`; proxy `/api/...` của Next.js phục vụ development và client cũ.
- WebSocket: kết nối trực tiếp tới `wss://trading-api.quanganh.org/v1/valuation/ws/...`.
- Production: `valuation.service` phục vụ `127.0.0.1:8000`, Nginx công bố `/v1/valuation/`.

## Cấu trúc

| Đường dẫn | Nội dung |
| --- | --- |
| `frontend-next/` | Giao diện, API proxy và kiểm thử frontend |
| `backend/` | API, nghiệp vụ, client dữ liệu và batch updater |
| `scripts/fetch/` | Bộ thu thập dữ liệu theo nguồn |
| `scripts/financials/` | Nhập và ghép dữ liệu báo cáo tài chính |
| `automation/` | Cron, systemd, backup và công cụ bảo trì |
| `data/sqlite/` | Database production; không commit hoặc xoá khi dọn source |
| `data/financial-statements/` | Tệp dữ liệu báo cáo tải về |
| `logs/`, `runtime/` | Nhật ký, cache và trạng thái vận hành |
| `docs/` | [Danh mục tài liệu kỹ thuật](README.md) |

## Vận hành VPS

```bash
systemctl status valuation.service
journalctl -u valuation.service -n 50 --no-pager
curl -sS http://127.0.0.1:8000/api/health
systemctl list-timers --all
crontab -l
```

Health check có thể trả `207` khi dịch vụ hoạt động nhưng dữ liệu hoặc ingestion
cần được kiểm tra. Xem từng mục trong JSON; không coi cảnh báo dữ liệu cũ là lỗi CPU/RAM.

- `python -m backend.services.export_log` cho biết IP nào đã tải gì (`--days`, `--ip`, `--csv`); sổ nằm ở `data/export_log.sqlite`, giữ 12 tháng. `automation/export_report.py` gửi tóm tắt 7 ngày qua Telegram lúc 20:00 Chủ nhật.
- `automation/setup_cron.sh --dry-run` chỉ hiển thị cron dự kiến.
- `automation/safe_run.sh` dùng khóa database, SQLite snapshot và kiểm tra chất lượng.
- Exit code `75` của ingestion nghĩa là còn phần chưa hoàn tất; dữ liệu thành công được giữ.
- Financials dùng `--resume-missing --resume-since-hours 144`; có lịch lấy bù các đêm tiếp theo.
- News/events lưu vị trí tiếp tục để lỗi ở một số mã không chặn mọi mã phía sau.
- `run_pipeline.py` cập nhật dữ liệu dẫn xuất và có ghi database; đây không phải lệnh test offline.
- `vci_forecasts.py` vẫn được bot Excel import cho dữ liệu dự báo có bearer token.

## Quy ước tên và endpoint

File Python dùng `snake_case`, component React dùng `PascalCase`; module route đặt
theo tài nguyên (`companies.py`, `financials.py`, `metrics.py`, `peers.py`).
Các URL dùng danh từ, chữ thường và gạch nối. Một số đường dẫn chính:

| Tài nguyên | URL |
| --- | --- |
| Báo cáo tài chính | `/api/stocks/{symbol}/financials` |
| Chỉ số tài chính | `/api/stocks/{symbol}/metrics` |
| Xuất báo cáo | `/api/exports/financials` |
| Danh mục workbook | `/api/workbooks` |
| Thống kê database | `/api/stats/database` |

URL cũ tiếp tục dùng cùng handler, method và chính sách cache. Xem
[hợp đồng API](api-contract.md) để biết query và schema của từng tài nguyên.

## Kiểm tra chất lượng

Frontend:

```bash
cd frontend-next
npm run lint
npm run build
```

Nếu môi trường chặn mở cổng nội bộ và Turbopack báo `binding to a port`
kèm `Operation not permitted`, chạy `npm run build:webpack` trong `frontend-next/`.
Lệnh này tạo bản production bằng Webpack và kiểm tra kiểu qua API TypeScript
để tránh lỗi đọc kết quả `tsc --showConfig` từ tiến trình con.

## Dữ liệu và khôi phục

Xem [backup/restore](valuation-data-backup.md),
[bảo trì SQLite](sqlite-maintenance.md) và [danh mục dữ liệu](data-inventory.md).
Không xoá WAL/SHM, lock, database hoặc bản sao lưu chỉ vì không được Git quản lý.
Các báo cáo kiểm tra theo ngày và hồ sơ migration cũ đã được đưa ra khỏi cây source;
tài liệu hiện hành nằm trong `docs/`.
