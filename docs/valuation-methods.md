# Định giá cổ phiếu · icb-matched-v3

Mô hình ước tính giá trị tại ngày tính. Giá mục tiêu của nhà cung cấp được hiển thị riêng. Giá trên trang có thể thay đổi khi người dùng sửa giả định hoặc trọng số.

## Kỳ dữ liệu và đơn vị

- EPS và BVPS tính bằng đồng trên mỗi cổ phiếu. Ưu tiên LNST thuộc cổ đông công ty mẹ của bốn quý và vốn chủ sở hữu sau khi trừ lợi ích cổ đông không kiểm soát, chia số cổ phiếu hiện tại. Xem `eps_source` và `bvps_source` khi thiếu báo cáo. Phát hành hoặc tăng vốn sau ngày chốt báo cáo có thể làm lệch số liệu.
- NTM xấp xỉ 12 tháng tới. Lấy tỷ trọng số ngày đã qua trong năm cho dự báo năm sau, phần còn lại cho năm hiện tại. Nếu chỉ có năm hiện tại, kết hợp phần còn lại với EPS TTM tăng theo giả định mô hình. Nếu chỉ có năm sau, dùng dự phóng nội bộ cho NTM và giữ số liệu theo năm trong bảng riêng.
- BVPS dự phóng suy ra từ EPS × P/E ÷ P/B cùng kỳ, cùng nguồn. Phép tính này cần cả ba đại lượng dương. Đây là số suy ra, có thể sai khi dữ liệu khác cơ sở pha loãng. Các bội số của chính cổ phiếu tại giá thị trường không được dùng làm bội số mục tiêu.

## Giá trị tham chiếu

- Lọc doanh nghiệp khác cùng ICB cấp 2 theo quy mô. Trung vị P/E và P/B tính độc lập, kết hợp với trung vị toàn ngành với trọng số tương đương 5 quan sát. Khi ít nhất 5 doanh nghiệp có cặp số hợp lệ, nhân trung vị này với trung vị tỷ số bội số NTM trên bội số hiện tại của từng doanh nghiệp. Kiểm tra giá suy từ hai năm lệch không quá 2%. Nếu thiếu, quy đổi P/E theo tăng trưởng mặc định của ngành, độc lập với tăng trưởng của mã đang xét.
- Công nghệ, tiện ích và nhóm thông thường kết hợp 60% P/E cơ bản hai giai đoạn với 40% tham chiếu khi tính được cả hai. Nhóm tài chính dùng P/E tham chiếu. Doanh nghiệp chu kỳ và bất động sản có EPS dương dùng 50% EPS qua chu kỳ (BVPS × trung vị ROE tối đa bốn năm và TTM) và 50% EPS gần nhất. Khi có cặp dự báo phù hợp, dùng EPS NTM quy về cùng cơ sở với P/E ngành thay cho EPS gần nhất. Trọng số 50/50 là giả định mô hình.
- Với tài chính, chỉ nhân BVPS NTM với P/B NTM của nhóm so sánh khi đủ dữ liệu. Quy giá trị này về hệ số trên BVPS hiện tại để kết hợp với các thành phần còn lại. Khi có từ 12 quý P/B dương trong 20 quý gần nhất, phần tham chiếu gồm 80% hệ số ngành đã điều chỉnh và 20% trung vị P/B riêng. P/B cơ bản tính bằng (ROE − g)/(Ke − g), giới hạn từ 0 đến 8. Khi đủ dữ liệu, P/B cuối gồm 60% cơ bản và 40% tham chiếu. Lịch sử riêng khi đó chiếm 8% của mô hình P/B.
- FCFF và FCFE giữ nguyên yêu cầu dòng tiền cơ sở dương. Không tự loại CAPEX mở rộng. EV/EBITDA chỉ để đối chiếu cho doanh nghiệp chu kỳ có từ 12 quý hợp lệ và ít nhất hai kỳ EBITDA hoạt động. EBITDA hoạt động xấp xỉ lợi nhuận gộp trừ chi phí bán hàng và quản lý, cộng khấu hao. Dùng trung vị EBITDA, trung vị bội số và cùng điều chỉnh tài sản, nợ, lợi ích thiểu số với FCFF. Trọng số bằng 0. Chưa có RNAV theo dự án.
- Kịch bản giữ trọng số của mô hình cơ sở kể cả khi giá trị một mô hình giảm về 0. P/E chịu cú sốc EPS ±2% và thay đổi chênh lệch Ke − g tối đa 1 điểm phần trăm. P/B tính lại thành phần cơ bản theo ROE ±1 điểm phần trăm và chênh lệch chiết khấu mới. Đây là phép thử độ nhạy, không phải xác suất hay dự báo kinh doanh từng mã.

## Kiểm tra

Chạy `.venv/bin/python -m unittest discover -s tests -p 'test_valuation*.py'` và `cd frontend-next && npm test`. So sánh `export.calculation`, `inputs.model_weights`, `valuations.weighted_average` và `scenarios.base.valuations.weighted_average`. Xem `inputs.ratio_history` để biết khoảng thời gian và số quý hợp lệ.

Kiểm tra hồi cứu ngày 28/12/2026 trên danh sách 231 mã dùng ngành hiện tại, các hệ số quý đã lưu và 20 quý đến thời điểm quan sát. So sánh trung vị ngành loại mã đang xét với phương án thay 20% bằng trung vị riêng, yêu cầu từ 5 mã cùng ngành và 12 quý hợp lệ. Sai số tuyệt đối tương đối trung vị của P/B sau bốn quý giảm từ 41,08% xuống 35,93% cho Q3/2024 và từ 36,87% xuống 34,06% cho Q3/2025. Với P/E, kết quả lần lượt là 31,99% xuống 29,69% và 49,55% lên 50,79%. Đây là kiểm tra một thành phần. Mẫu hiện tại có thiên lệch sống sót và dữ liệu có thể đã được điều chỉnh lại. Chưa có kiểm định độc lập toàn bộ mô hình hoặc lợi suất danh mục.
