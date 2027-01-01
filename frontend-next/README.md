# Frontend Quang Anh Stocks

Ứng dụng Next.js, React và TypeScript cho nền tảng nghiên cứu cổ phiếu.
Xem [README dự án](../README.md) để biết tổng quan và cách chạy backend.

## Bắt đầu

Chạy từ `frontend-next/`:

```bash
npm ci
cp .env.example .env.local
npm run dev
```

Các lệnh hỗ trợ: `npm run lint`, `npm run test:api`, `npm run build`, `npm run start`.
`npm run start` cần bản build đã hoàn tất.

## Kết nối API

Trên production, trình duyệt gọi trực tiếp API công khai:

```text
Trình duyệt -> trading-api.quanganh.org/v1/valuation/... -> Flask API
```

| Biến | Vai trò |
| --- | --- |
| `BACKEND_API_URL` | Backend cho server rendering ở production |
| `BACKEND_API_URL_LOCAL` | Backend cho môi trường development |
| `NEXT_PUBLIC_API_BASE_URL` | Gốc REST API phía trình duyệt |
| `NEXT_PUBLIC_BACKEND_WS_URL` | Địa chỉ WebSocket phía trình duyệt |

Giá trị production của HTTP và WebSocket lần lượt là
`https://trading-api.quanganh.org/v1/valuation` và `wss://trading-api.quanganh.org/v1/valuation`.
Local thường dùng `http://127.0.0.1:8000/api` và `ws://127.0.0.1:8000`.
Website production không có đường dẫn `/api`. Khi chạy `npm run dev`, `next.config.mjs` chuyển `/api/...` tới backend local. WebSocket kết nối trực tiếp tới VPS. Không đặt địa chỉ backend rải rác trong component.

Không dùng lại `NEXT_PUBLIC_API_URL` hoặc `NEXT_PUBLIC_REALTIME_API_URL`.
Thay đổi biến `NEXT_PUBLIC_*` cần build và triển khai lại frontend.

## Cấu trúc chính

| Đường dẫn | Nội dung |
| --- | --- |
| `src/app/` | Trang và route |
| `src/components/` | Giao diện theo tính năng và UI dùng chung |
| `src/hooks/`, `src/contexts/` | Hook và trạng thái dùng chung |
| `src/lib/` | API client, kiểu dữ liệu, formatter và xuất Excel |
| `public/ticker_data.json` | Danh mục mã dùng cho frontend và Excel |
| `scripts/` | Kiểm thử, kiểm tra bản dịch và công cụ phát triển |

## Kiểm tra và triển khai

```bash
npm run lint
npm test
npm run build
```

Nếu môi trường sandbox chặn tạo cổng loopback, Turbopack có thể báo `binding to a port: Operation not permitted` khi xử lý CSS. Có thể dùng `npm run build:webpack` để kiểm tra production build; lệnh này vẫn cần quyền tạo các tiến trình con. Đây là tùy chọn dự phòng, không thay đổi build mặc định.

Để kiểm tra kết nối local, mở `/api/health` qua frontend khi backend local đang chạy.
Frontend production chạy trên VPS và tự cập nhật từ `origin/main`; source chưa commit
không lên website. Xem [cách triển khai](../docs/frontend-hosting.md). Không đưa secret phía server vào biến `NEXT_PUBLIC_*`.
