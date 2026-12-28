# Quang Anh Stocks

Nền tảng phân tích và định giá cổ phiếu Việt Nam, bao phủ hơn 1.500 mã trên HOSE và UPCOM.

**Website: [stock.quanganh.org](https://stock.quanganh.org)** · Tiếng Việt, English, 中文

## Tính năng

- **Định giá cổ phiếu**: ước tính giá trị theo nhiều mô hình, cho phép tự chỉnh giả định và trọng số, xem các kịch bản và tải kết quả ra Excel hoặc PDF.
- **Trang cổ phiếu**: giá, biểu đồ kỹ thuật, báo cáo tài chính, chỉ số, cổ đông và so sánh cùng ngành.
- **Bộ lọc**: tìm và so sánh cổ phiếu theo các chỉ số như P/E, P/B và ROE.
- **Thị trường**: chỉ số trực tiếp, bản đồ nhiệt, giao dịch khối ngoại, mùa báo cáo kết quả kinh doanh, lịch sự kiện và tin tức.
- **Vĩ mô và quỹ**: dữ liệu kinh tế, tỷ giá, giá vàng và hiệu quả các quỹ mở.

## Phương pháp định giá

| Mô hình | Cách tiếp cận |
| --- | --- |
| FCFF | Chiết khấu dòng tiền tự do của doanh nghiệp |
| FCFE | Chiết khấu dòng tiền tự do của vốn chủ sở hữu |
| P/E | Kết hợp P/E cơ bản với tham chiếu cùng ngành |
| P/B | Kết hợp P/B cơ bản với tham chiếu cùng ngành |
| Graham | Giá trị tham khảo từ EPS và giá trị sổ sách |

Trọng số thay đổi theo ngành. Ví dụ, ngân hàng chỉ dùng P/E và P/B, còn nhóm công nghệ dựa vào FCFF, FCFE và P/E.
Công thức, nguồn dữ liệu và giới hạn của mô hình được trình bày trong [phương pháp định giá](docs/valuation-methods.md).

## Công nghệ

- **Frontend**: Next.js 16, React 19, TypeScript, Tailwind CSS
- **Backend**: Python, Flask, SQLite, WebSocket

## Chạy thử

Cần Python 3 và Node.js 20.9 trở lên. Repo không kèm cơ sở dữ liệu, nên bản chạy local
chưa có dữ liệu thị trường cho tới khi chạy các bộ thu thập trong `scripts/fetch/`.

```bash
git clone https://github.com/quanganhtapcode/valuation.git
cd valuation
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/gunicorn --worker-class gevent --bind 127.0.0.1:8000 backend.server:app
```

Mở terminal thứ hai tại thư mục dự án:

```bash
cd frontend-next
npm ci
cp .env.example .env.local
npm run dev
```

Trong `.env.local`, đặt `NEXT_PUBLIC_API_BASE_URL=/api` và
`NEXT_PUBLIC_BACKEND_WS_URL=ws://127.0.0.1:8000`, rồi mở <http://localhost:3000>.

## Tài liệu

- [Tài liệu kỹ thuật](docs/README.md)
- [API](docs/api-contract.md)
- [Frontend](frontend-next/README.md)

## Lưu ý

Kết quả định giá là ước tính phục vụ nghiên cứu, không phải khuyến nghị đầu tư.

## Giấy phép

[MIT](LICENSE)
