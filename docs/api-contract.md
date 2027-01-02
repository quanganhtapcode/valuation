# Quy ước API công khai

Frontend gọi REST trực tiếp tới `https://trading-api.quanganh.org/v1/valuation`. Trong các bảng dưới, `/api` là tiền tố nội bộ Flask; khi gọi công khai, thay bằng `/v1/valuation`. Website không còn proxy `/api`; đường dẫn này chỉ có khi chạy frontend local. Xem `public-api-architecture.md`.

## Đặt tên và tương thích

- Dùng danh từ số nhiều cho tập tài nguyên: `/stocks`, `/companies`, `/financials`.
- Đặt mã chứng khoán trước tài nguyên con: `/stocks/{symbol}/price-history`. Chuẩn hóa mã thành chữ hoa và mã hóa bằng `encodeURIComponent` khi tạo URL.
- Dùng chữ thường và dấu gạch nối; tên công khai mô tả dữ liệu, không phụ thuộc nhà cung cấp như `vci` hoặc `fireant`.
- Dùng query cho bộ lọc, khoảng thời gian và phân trang. GET đọc dữ liệu; POST tính định giá với giả định trong JSON body.
- Các URL dài trước đây (`/stocks/{symbol}/financial-statements`, `/financial-statements/exports`, `/financial-statements/workbooks/manifest`) tiếp tục hoạt động. Tên hiện hành lần lượt là `/stocks/{symbol}/financials`, `/exports/financials` và `/workbooks`.
- Giữ URL cũ làm alias để client đang chạy tiếp tục hoạt động. Alias dùng cùng handler, HTTP method, validation và giới hạn tải; không chuyển hướng HTTP.
- Code mới chỉ dùng đường dẫn chuẩn. Không thêm đường dẫn cũ vào component hoặc tạo thêm tên đồng nghĩa. Manifest chung nằm tại [lib/api/routeAliases.json](../frontend-next/src/lib/api/routeAliases.json), được cả backend và frontend đọc; URL của frontend tập trung tại [lib/api/core.ts](../frontend-next/src/lib/api/core.ts).

## Cổ phiếu và doanh nghiệp

Các đường dẫn dưới đây là GET, trừ nơi ghi method khác. `{symbol}` minh họa bằng `FPT`.

| Đường dẫn chuẩn | Tham số chính | Response thành công |
| --- | --- | --- |
| `/api/stocks/{symbol}` | `period=year\|quarter`, `fetch_price=true` nếu cần giá mới | Object phẳng gồm thông tin cổ phiếu, chỉ số và lịch sử |
| `/api/stocks/{symbol}/summary` | `realtime=0` để chỉ lấy dữ liệu nền | Object phẳng: `success`, `symbol`, thông tin cơ bản, giá và chỉ số chính |
| `/api/stocks/{symbol}/profile` | — | Object phẳng: `success`, `symbol`, `name`, `exchange`, `industry`, `company_profile` |
| `/api/companies/{symbol}/profile` | — | Hồ sơ xuất sẵn: `company_name`, `company_profile`, `history`, vốn điều lệ…; khác schema của stock profile |
| `/api/companies/{symbol}/description` | `lang=vi\|en` | `{ available, profile, source }`, mô tả đa ngôn ngữ từ backend |
| `/api/stocks/{symbol}/overview` | — | Object gộp summary, profile và các chuỗi chỉ số |
| `/api/stocks/{symbol}/quote` | — | Object phẳng: `success`, `symbol`, `current_price`, thay đổi giá, khối lượng, `orderbook`… |
| `/api/stocks/quotes` | `symbols=FPT,VCB` | Object theo mã: `{ "FPT": { "price": …, "changePercent": …, "companyName": …, "exchange": … } }` |
| `/api/stocks/overviews` | `symbols=FPT,VCB` | Object theo mã chứa overview tương ứng |
| `/api/stocks/{symbol}/price-history` | `period=1M\|3M\|6M\|1Y\|2Y\|3Y\|5Y\|ALL`, `format=rows\|columns` | `{ success, symbol, data: […], count, source, latest_date }`; dạng `columns` khai báo tên cột một lần |
| `/api/stocks/{symbol}/valuation-history` | `limit`, tối đa 250 | `{ success, symbol, period, source, count, data: […] }`, chỉ số PE/PB theo ngày |
| `/api/stocks/{symbol}/chart-data` | `period=quarter\|year` | `{ success, symbol, period, count, data: […] }`, chỉ số tài chính theo kỳ |
| `/api/stocks/{symbol}/ratio-history`, `/ratio-series` | — | Object chứa các chuỗi chỉ số phục vụ biểu đồ |
| `/api/stocks/{symbol}/financials` | `type=income\|balance\|cashflow\|ratio\|note`, `period=quarter\|year`, `limit` | Mảng bản ghi trực tiếp; mỗi bản ghi gồm kỳ báo cáo và các trường tài chính |
| `/api/stocks/{symbol}/financials/fields` | `type` | `{ data: […], field_map, field_map_en }`, nhãn và cấu trúc trường |
| `/api/stocks/{symbol}/financials/layout` | `type`, `label_lang` | `[{ key, label, indent, unit? }]`, các dòng đúng thứ tự như file Excel; `key` rỗng là tiêu đề, `"0"` là dòng luôn bằng 0 |
| `/api/stocks/{symbol}/metrics` | — | `{ success, symbol, data: […] }`, bản ghi chỉ số gần nhất |
| `/api/stocks/metrics` | `icb_l3` nếu lọc ngành | `{ success, count, icb_l3, data: […] }` |
| `/api/stocks/metrics/sectors` | — | `{ success, sectors: […] }` |
| `/api/stocks/{symbol}/news` | `compact=1` để giảm trường không cần cho danh sách | `{ success, data: […] }` |
| `/api/stocks/{symbol}/events`, `/feed` | Feed dùng `tab` | Object chứa `data` và thông tin snapshot như `stale`, `partial`, `refresh_pending` khi có |
| `/api/market/events` | `date=YYYYMMDD`, mặc định ngày Việt Nam; hoặc `fromDate`, `toDate` tối đa 7 ngày | Mảng sự kiện trực tiếp, lấy đủ các trang Vietcap và cache kết quả thành công 15 phút theo phạm vi ngày; timeout trả 504, lỗi nguồn/schema trả 502, không cache lỗi thành mảng rỗng. Lịch nhóm theo `displayDate1` hoặc `displayDate2` theo cách lọc ngày của Vietcap; ngày thông báo lấy `publicDate` |
| `/api/market/events/economic` | `fromDate`, `toDate` dạng `YYYYMMDD`, tối đa 367 ngày | Mảng lịch công bố kinh tế: `kind`, `date` (ngày Việt Nam), `starts_at` (UTC hoặc null), `period`, `importance`, `source`, `figures` (danh sách `name`, `actual`, `forecast`, `previous`, `unit` là `%`, `K`, `$B` hoặc rỗng với chỉ số điểm; giá trị chưa có là null); ngày không hợp lệ trả 400, chưa có dữ liệu trả 503 |
| `/api/market/events/export` | `fromDate`, `toDate` dạng `YYYYMMDD`, từ ngày ≤ đến ngày | File XLSX; ngày không hợp lệ trả 400, timeout trả 504, lỗi nguồn trả 502 |
| `/api/stocks/{symbol}/peers` | — | `{ success, data: […] }` |
| `/api/stocks/{symbol}/peer-valuations` | `mode=quarter\|year` | `{ success, data: […], medianPe, industry, period }` |
| POST `/api/stocks/{symbol}/valuation` | JSON body chứa giả định định giá | Kết quả từ dịch vụ định giá, giữ schema từng mô hình |
| GET/POST `/api/stocks/{symbol}/valuation/sensitivity` | Giả định và khoảng biến thiên | Ma trận độ nhạy định giá |
| `/api/companies`, `/api/companies/search` | Danh sách: `exchange`, `page`, `limit`; tìm kiếm: `q`, `limit` | Mảng doanh nghiệp trực tiếp |

Các tài nguyên cổ phiếu khác dùng cùng cấu trúc tên: `/shareholders`, `/financial-dashboard`, `/revenue-profit`, `/loan-breakdown`, `/technical`, `/ai-analysis`, `/freshness`. Client mới dùng `/technical?timeframe=1h|1d|1w&compact=1`; đường dẫn cũ `/technical/ONE_DAY` và giá trị `ONE_HOUR`, `ONE_DAY`, `ONE_WEEK` vẫn hoạt động. `/ai-analysis` có thể trả `available: false` khi chưa có bài phân tích.

## Thị trường và tải dữ liệu

| Đường dẫn chuẩn | Nội dung / response chính |
| --- | --- |
| `/api/market/indices` | Mảng snapshot chỉ số; thay tên phụ thuộc nguồn `/market/vci-indices` |
| `/api/market/indices/history?index=VNINDEX&days=30` | Mảng lịch sử chỉ số; `compact=1` chỉ giữ ngày, điểm đóng cửa và khối lượng |
| `/api/market/index-valuations` | Lịch sử PE/PB của chỉ số; query `index`, `metric`, `timeFrame` |
| `/api/market/overview` | Object gộp `watchlistPrices`, biểu đồ định giá, tin tức và heatmap; lọc bằng `symbols`, `news_size`, `heatmap_limit`… |
| `/api/market/macro/gdp` | Object các chỉ tiêu GDP và thương mại |
| `/api/market/macro/indicators` | Object chỉ tiêu vĩ mô theo nhóm; query `types=GDP,Trade`, `full=1` |
| `/api/market/news` | `{ success, data: […] }`; query `page`, `size`, `compact=1` |
| `/api/market/funds` | `{ success, data: […], count, fetched_at, source, stale? }` |
| `/api/market/funds/{symbol}` | `{ success, fund, history, yearly_returns, … }` |
| `/api/financials/years` | `{ first_year, last_year }` |
| `/api/financials/fields` | Bảng mã trường tài chính từ backend; `section`, `fields`, `compact=1` lọc đúng dữ liệu cần |
| `/api/exports/financials` | File báo cáo theo phạm vi lựa chọn; Excel tối đa 100 mã (HTTP 413 khi vượt); giữ `Content-Type` và `Content-Disposition` |
| `/api/exports/jobs` | `kind=financials\|market\|archive` cùng tham số của file cần tải. Gọi lặp lại đến khi `state` là `ready` để nhận `url`; trong lúc chờ có `done`, `total` |
| `/api/exports/packs` | Gói CSV toàn thị trường dựng sẵn: `kind` và `query` dùng cho `/api/exports/jobs`, `ready`, `size`, `updated` |
| `/api/workbooks` | `{ success, files: […], count, missing }`, URL tải workbook gốc |
| `/api/workbooks/archive` | File ZIP chứa workbook gốc |
| `/api/stocks/{symbol}/workbook` | Object chứa URL workbook gốc |
| `/api/stocks/{symbol}/report` | Tải báo cáo của một mã |
| `/api/stats/database` | Thống kê database; tương thích `/api/db/stats` |
| `/api/health` | Trạng thái sức khỏe dịch vụ và dữ liệu |

Các tên đã rõ nghĩa như `/market/screener`, `/market/heatmap`, `/market/top-movers`, `/market/foreign-flow`, `/market/world-indices`, `/market/events`, `/market/earnings-releases`, `/market/macro/rates` tiếp tục được sử dụng.

## JSON và lỗi

Client mới dùng `schema=2`: thành công trả `{ data, meta? }`, lỗi trả `{ error }`.
Giá và summary có các nhóm nghiệp vụ rõ ràng; metadata tách khỏi dữ liệu. Chi tiết
và ví dụ ở `api-response-schema.md`. Các mô tả response cũ trong bảng ở trên vẫn
áp dụng cho request không có `schema=2` và được adapter frontend hỗ trợ.

Response thành công giữ schema theo endpoint để tương thích: có endpoint trả object phẳng, có endpoint trả mảng, có endpoint dùng `{ success, data }`. Việc chuẩn hóa tên URL không tự bọc thêm một lớp `data` hay đổi tên tất cả trường. Khi đổi schema sau này, phải cập nhật type, client và kiểm thử tương ứng.

JSON dùng UTF-8 và dạng gọn mặc định. Chỉ thêm `?pretty=1` khi cần thụt dòng để đọc; User-Agent của curl hay trình duyệt không làm thay đổi cách định dạng.

## Response gọn cho client mới

- `compact=1` là lựa chọn rút gọn có chủ đích tại endpoint hỗ trợ; không tự ý bỏ giá trị `0`, `false` hoặc `null` trên toàn bộ API.
- `/stocks/VCB/price-history?period=1Y&snapshot=1&format=columns` trả tên cột trong `columns`, mỗi phần tử `data` là một hàng cùng thứ tự. Giữ nguyên giá trị và độ chính xác; không làm tròn để giảm dung lượng. Frontend giải mã về object tại một helper chung.
- `/financials/fields?compact=1&section=INCOME_STATEMENT` chỉ lấy một nhóm. `section` nhận danh sách nhóm cách nhau bằng dấu phẩy. `fields=field,titleVi,titleEn` lấy riêng nhãn hiển thị. Chỉ các nhóm và trường trong danh sách cho phép được chấp nhận; sai trả 400.
- Bản field-code gọn bỏ `name`, `parent` và `fullTitleVi/fullTitleEn` khi trùng với nhãn ngắn. Nhãn đầy đủ khác nội dung vẫn giữ; giao diện dùng nhãn đầy đủ hoặc nhãn ngắn dự phòng.
- `/stocks/VCB/technical?timeframe=1d&compact=1` giữ dữ liệu chỉ báo, mã, kỳ và thời điểm cập nhật; bỏ trace ID, mã trạng thái và thông điệp debug của nguồn.
- `/stocks/VCB/ai-analysis?compact=1` trả `analysis` và `news` dưới dạng JSON object, bỏ bài văn bản lặp, model và các bản sao năm/quý. Giữ `available`, `ticker`, `quarter`, `generated_at`; adapter frontend tương thích với component cũ.
- JSON cacheable có ETag và hỗ trợ `If-None-Match` → HTTP 304, không truyền lại body khi không đổi. Không gắn ETag cho giá trực tiếp, lỗi, POST hoặc stream tải file. Trình duyệt tự revalidate; client không cần tự thêm header gây CORS preflight.

Ví dụ lịch sử gọn:

```json
{"success":true,"symbol":"VCB","columns":["date","open","high","low","close","volume"],"data":[["2026-10-27",58000,59000,57000,58500,1200000]],"count":1,"source":"sqlite","latest_date":"2026-10-27"}
```

Các định dạng đầy đủ và alias cũ vẫn giữ để tương thích. Dùng danh từ rõ nghĩa (`quote`, `summary`, `financials`, `price-history`), không đổi thành mã viết tắt khó đọc chỉ để rút ngắn URL. Phần tiết kiệm chính nằm ở body, nén và tránh tải lại dữ liệu.

Lỗi HTTP dùng cùng cấu trúc tại backend:

```json
{"success":false,"error":{"code":"NOT_FOUND","message":"Symbol not found"}}
```

HTTP status giữ nguyên ý nghĩa: 400 dữ liệu đầu vào sai, 404 không tìm thấy, 405 sai method, 429 vượt giới hạn, 500 lỗi xử lý, 502 lỗi kết nối upstream, 503 tạm thời chưa có dữ liệu, 504 quá thời gian chờ. Client kiểm tra status và `error.code`; không phụ thuộc chuỗi `message`. Proxy giữ `Retry-After` khi backend yêu cầu chờ rồi thử lại.

## Cache và dung lượng

| Nhóm dữ liệu | Chính sách mặc định |
| --- | --- |
| Giá trực tiếp, orderbook, chỉ số hiện tại, overview có giá mới, lịch sử giá cập nhật, macro rates | `no-store` |
| Lỗi, health, file export và manifest chứa URL tải | `no-store` |
| `/market/heatmap` | Lọc theo `exchange` hoặc `board=PRIME/STANDARD` (hai bảng của HOSE). Snapshot tại CDN 5 giây, `stale-while-revalidate=10`; browser `max-age=0` |
| Tin tức, sự kiện, quỹ | 30 giây; cho phép phục vụ bản cũ trong lúc cập nhật theo header |
| Báo cáo và chuỗi tài chính, summary với `realtime=0` | 120 giây |
| Hồ sơ doanh nghiệp và danh mục ít thay đổi | 600 giây |

Alias cũ và URL chuẩn dùng cùng chính sách. `cache=no-store` hoặc `nocache=1` trả về `no-store`. TTL này là header HTTP của backend, tách với thời gian cập nhật nguồn và cache bên trong backend.

Heatmap dùng cache ngắn. Chỉ response thành công được chia sẻ; lỗi và yêu cầu bỏ cache vẫn `no-store`. Các endpoint giá trực tiếp giữ nguyên chính sách, và fetch từ Next.js tới backend không tạo cache lưu lâu dài.

Ưu tiên endpoint nhỏ đúng nhu cầu và `compact=1` khi chỉ hiển thị danh sách tin; không tải overview đầy đủ để chỉ lấy giá. `/market/overview?compact=1` chỉ trả `indexValuationChart`, bỏ bản sao `peChart` và rút gọn tin. Proxy chuyển tiếp body dạng stream, giữ status và header tải file; không giải mã rồi mã hóa lại toàn bộ JSON thành công. Proxy chỉ cache tại CDN, không tạo thêm một lớp cache fetch lâu dài trong Next.js.

## Triển khai

Browser gọi trực tiếp các URL chuẩn; các fetch server-side vẫn dịch URL theo manifest chung. Triển khai backend trước frontend khi thêm định dạng response hoặc tham số mới. Backend và proxy cần `frontend-next/src/lib/api/routeAliases.json` cùng `lib/api/cacheRules.json`; backend không cần cài hay build Node để đọc chúng.

Không xóa alias trong cùng đợt chuyển đổi. Trước khi bỏ một URL cũ, cần kiểm tra các client còn dùng nó và công bố thay đổi hợp đồng. Các tối ưu Python có hiệu lực khi tiến trình backend nạp phiên bản mới.

## Tải dữ liệu thị trường

`GET /api/exports/catalog` trả danh mục bộ dữ liệu, cột, nguồn, khả năng lọc ngày/mã và `available` dựa trên dữ liệu thực tế. Mỗi bộ có `labels` (ý nghĩa từng cột), `examples` (một dòng mẫu), `first_date`, `last_date`, `rows` và `options` (danh sách mã với chỉ số, quỹ, vĩ mô); các giá trị này được giữ 10 phút. Không có đường dẫn database hoặc SQL trong response.

`GET /api/exports/market` xuất CSV UTF-8 có BOM hoặc Excel, với các query:

| Query | Ý nghĩa |
| --- | --- |
| `dataset` | Một ID trong danh mục bên dưới |
| `format` | `csv` (mặc định) hoặc `xlsx` |
| `from`, `to` | Ngày ISO `YYYY-MM-DD`, bao gồm cả ngày cuối; chỉ dùng cho dữ liệu lịch sử. Với `format=xlsx`, bắt buộc có cả hai và khoảng ngày tối đa một năm |
| `columns` | Các cột cần lấy, cách nhau bằng dấu phẩy; bỏ trống để lấy tất cả. Tên cột theo `layout` đang dùng |
| `symbols` | Tối đa 50 mã, cách nhau bằng dấu phẩy; bắt buộc cho `stock-prices` |

Các ID: `index-valuations`, `index-prices`, `stock-prices`, `daily-ratios`, `companies`, `hose-boards`, `screener`, `foreign-flow`, `macro-prices`, `news-events`, `fund-nav`, `market-breadth`. `companies`, `hose-boards` và `screener` là bản mới nhất; không nhận bộ lọc ngày. `foreign-flow` là giao dịch toàn thị trường theo phút, không phải từng cổ phiếu. `macro-prices` chứa chuỗi Yahoo Finance và các mã `ECONOMICS:...` từ TradingView. Cột `board` (PRIME / STANDARD) nay nằm trong `companies`; `hose-boards` chỉ còn giữ cho liên kết cũ và không có trong catalog. Độ phủ phụ thuộc dữ liệu đã thu thập; không tự gọi nguồn ngoài hoặc nội suy để lấp ô trống.

Ví dụ: `/api/exports/market?dataset=stock-prices&symbols=FPT,VCB&from=2026-01-01&to=2026-10-23&format=xlsx`.

Giới hạn 100.000 dòng/tệp và giới hạn lượt tải hiện hành. Vượt số dòng, hoặc tải Excel quá một năm, trả HTTP 413 và yêu cầu thu hẹp bộ lọc; không trả file bị cắt. HTTP 404 khi không có dòng phù hợp, 400 khi bộ lọc sai và 503 khi kho dữ liệu chưa sẵn sàng. Thành công có `X-Export-Rows`, `Content-Disposition` và `Cache-Control: no-store`. Excel trình bày như file báo cáo tài chính: thông tin chung ở đầu sheet, tên cột ở hàng 8, và một sheet mô tả cột. Để đọc bằng chương trình, hãy dùng CSV hoặc Stata. Các chuỗi có thể bị hiểu là công thức bảng tính được bảo vệ; giá trị số giữ nguyên.

`GET /api/market/index-valuations?snapshot=1&compact=1&timeFrame=1Y` đọc trực tiếp lịch sử VNINDEX trong SQLite, không chờ upstream khi thiếu phiên gần nhất. Response giữ thống kê và độ chính xác, thêm `data_as_of` và `stale`. Lịch sử được cập nhật bởi pipeline định kỳ; giá hiện tại tiếp tục qua quote stream. Snapshot có TTL CDN 5 giây, browser không giữ cache; không có dữ liệu trả 503 `no-store`. Các lời gọi không có `snapshot=1` giữ cơ chế bổ sung OHLC hiện hành.
