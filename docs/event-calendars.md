# Đồng bộ lịch sự kiện

Trang Sự kiện hiển thị lịch doanh nghiệp Vietcap và widget kinh tế do Investing.com cung cấp. Người xem có thể chọn GMT+7 hoặc mở lịch gốc. API lịch kinh tế Mỹ từ Fed, BLS và BEA vẫn có thể dùng độc lập với widget. Job đồng bộ mặc định mỗi 30 phút. Lịch doanh nghiệp được lưu theo tuần, từ tuần trước đến hai tuần sau. Khi chưa có snapshot cho một phạm vi, API doanh nghiệp dùng đường gọi Vietcap hiện có. Lịch quốc tế chỉ đọc SQLite.

Mỗi nguồn ghi snapshot riêng sau khi đồng bộ thành công. Nếu nguồn lỗi, bản trước vẫn được phục vụ và đánh dấu cũ sau một giờ. Nếu nguồn chưa đồng bộ lần nào, tab Quốc tế hiển thị trạng thái đó. Fed cung cấp ngày họp và lịch dùng 14:00 giờ New York vào ngày kết thúc cho quyết định FOMC định kỳ. Lịch hiển thị ngày và giờ theo Việt Nam, bao gồm trường hợp công bố sau nửa đêm.

## Vận hành trên VPS

Sau khi triển khai backend, chạy lần đầu bằng tài khoản chạy collector, hoặc dùng service bên dưới. Đường dẫn SQLite mặc định là `data/sqlite/event_snapshots.sqlite`. Nếu đặt `EVENT_SNAPSHOT_DB_PATH`, cấu hình cùng đường dẫn cho collector và backend. Tài khoản collector cần quyền ghi vào thư mục, còn backend cần quyền đọc.

```bash
sudo install -m 644 automation/event-calendars.{service,timer} /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now event-calendars.timer
sudo systemctl start event-calendars.service
journalctl -u event-calendars.service -n 50
```

Job ghi nhận lỗi theo từng nguồn và trả mã khác 0 nếu có nguồn lỗi. Các nguồn thành công trong cùng lần chạy vẫn được lưu. Có thể tạo lại SQLite bằng job đồng bộ.
