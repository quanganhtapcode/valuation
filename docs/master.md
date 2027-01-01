# Trang /master

Trang riêng của chủ site tại `/vi/master` (và `/en`, `/cn`): tải bộ dữ liệu, xem bảng, chạy SQL chỉ đọc.
Trang không có trong menu, sitemap, và không được index hay cache.

## Mật khẩu

```bash
cd /var/www/valuation && .venv/bin/python -m backend.master.password
```

Lệnh hỏi mật khẩu (ít nhất 12 ký tự) và lưu hash vào `.env` dưới tên `MASTER_PASSWORD_HASH`. Mật khẩu mới có
hiệu lực ngay, không cần khởi động lại, và đăng xuất mọi phiên cũ. Xóa dòng đó trong `.env` là khóa trang.

- Phiên kéo dài 12 giờ. Sai 5 lần thì địa chỉ đó chờ 15 phút; sai 100 lần trong một giờ thì mọi địa chỉ đều chờ.
- Muốn đăng xuất mọi phiên hoặc gỡ chặn ngay: xóa `/var/cache/valuation-master/auth.sqlite`.

## Tải dữ liệu

- **Báo cáo tài chính** và **Thị trường và vĩ mô**: cùng tên cột, đơn vị và định dạng với trang Downloads (CSV, Excel, Stata), nhưng không giới hạn số dòng, số mã, số năm hay số lần tải. "Tất cả doanh nghiệp" gồm cả mã đã hủy niêm yết.
- **Bảng gốc** và **Lệnh SQL**: dữ liệu đúng như đang lưu, tải CSV hoặc Excel.
- Excel dài hơn 1.048.576 dòng được chia sang sheet mới. CSV và Stata lớn hơn 50 MB được nén thành ZIP.

## Cấu trúc

- `backend/routes/master.py`: kiểm tra phiên, nguồn gốc yêu cầu và mã CSRF cho mọi endpoint.
- `backend/master/sources.py`: danh sách database được phép mở. Thêm database mới ở đây hoặc `backend/db.py`.
- `backend/master/worker.py`: chạy từng câu lệnh trong tiến trình riêng, chỉ đọc.
- `backend/master/dataset.py`: tạo bộ dữ liệu không giới hạn từ phần xuất của trang Downloads.
- `frontend-next/src/app/api/master`: chuyển tiếp tới backend. Backend từ chối yêu cầu đến từ tên miền API công khai.
- `/var/cache/valuation-master` (đổi bằng `MASTER_DIR`): phiên và tệp đã tạo; nằm ngoài `data/` để không bị sao lưu.

## Giới hạn bảo vệ server

| | Xem và SQL trên trang | Tạo tệp |
|---|---|---|
| Thời gian | 45 giây | không giới hạn |
| Chạy cùng lúc | 3 | 2, các tệp sau xếp hàng |
| Bộ nhớ | 2 GB | 2 GB |
| Số dòng | 200 mỗi trang | không giới hạn |

Tạo tệp sẽ dừng khi ổ đĩa còn dưới 5 GB. Tệp được giữ 24 giờ.

## Giới hạn của trang Downloads công khai

| | Downloads | Master |
|---|---|---|
| RAM mỗi tệp | 1 GB | 2 GB |
| CPU mỗi tệp | 1 nhân | 3 nhân |
| Thời gian tạo | 30 phút | không giới hạn |
| Tạo cùng lúc | 2 (1 tệp lớn, 1 tệp nhỏ), chờ tối đa 8 | 2 |
| Lượt tải | 20 tệp mới mỗi giờ mỗi địa chỉ | không giới hạn |
| Giữ tệp | 36 giờ từ lần dùng cuối | 24 giờ |

Mọi tệp và các việc chạy nền khác dùng chung tối đa 3 trên 6 nhân (`valuation.slice`). Tệp vượt mức RAM bị dừng riêng, không ảnh
hưởng tới web. Mức nằm ở `LIMITS` trong `backend/services/export_jobs.py` và `FILE_LIMITS` trong `backend/master/jobs.py`.
Tệp cũ được dọn mỗi giờ (`python -m backend.services.export_jobs --clean`).
