"""Vietnamese and English labels shared by the download formats."""
from flask import has_request_context, request


def language():
    return request.args.get("label_lang", "vi") if has_request_context() else "vi"


def localized(vi, en):
    return en if language() == "en" else vi


# Aliases cover both source columns and normalized projections.
_NAMES = {
    "ticker symbol": ("Mã chứng khoán", "Ticker symbol"),
    "source": ("Nguồn dữ liệu", "Data source"),
    "period period_kind": ("Loại kỳ báo cáo", "Reporting period type"),
    "year year_report": ("Năm báo cáo", "Reporting year"),
    "quarter quarter_report": ("Quý báo cáo", "Reporting quarter"),
    "period_months": ("Mã kỳ (1–4 là quý, 5 là năm)", "Period code (1–4 quarterly, 5 annual)"),
    "public_date published_date": ("Ngày công bố", "Publication date"),
    "period_date": ("Kỳ dữ liệu", "Data period"),
    "pe": ("Hệ số giá trên thu nhập (P/E)", "Price-to-earnings ratio (P/E)"),
    "pb": ("Hệ số giá trên giá trị sổ sách (P/B)", "Price-to-book ratio (P/B)"),
    "ps": ("Hệ số giá trên doanh thu (P/S)", "Price-to-sales ratio (P/S)"),
    "price_to_cash_flow": ("Giá trên dòng tiền", "Price-to-cash-flow ratio"),
    "ev_to_ebitda": ("Giá trị doanh nghiệp trên EBITDA", "Enterprise value to EBITDA"),
    "roe": ("Tỷ suất lợi nhuận trên vốn chủ sở hữu", "Return on equity"),
    "roa": ("Tỷ suất lợi nhuận trên tài sản", "Return on assets"),
    "roic": ("Tỷ suất lợi nhuận trên vốn đầu tư", "Return on invested capital"),
    "gross_margin grossMargin gross_margin_pct": ("Biên lợi nhuận gộp", "Gross profit margin"),
    "after_tax_margin netMargin net_margin_pct": ("Biên lợi nhuận sau thuế", "Net profit margin"),
    "ebit_margin": ("Biên EBIT", "EBIT margin"),
    "pre_tax_margin": ("Biên lợi nhuận trước thuế", "Pre-tax profit margin"),
    "debt_to_equity": ("Nợ trên vốn chủ sở hữu", "Debt-to-equity ratio"),
    "financial_leverage": ("Đòn bẩy tài chính", "Financial leverage"),
    "current_ratio": ("Hệ số thanh toán hiện hành", "Current ratio"),
    "quick_ratio": ("Hệ số thanh toán nhanh", "Quick ratio"),
    "cash_ratio": ("Hệ số thanh toán tiền mặt", "Cash ratio"),
    "asset_turnover": ("Vòng quay tài sản", "Asset turnover"),
    "day_sale_outstanding": ("Số ngày thu tiền bình quân", "Days sales outstanding"),
    "days_inventory_outstanding": ("Số ngày tồn kho bình quân", "Days inventory outstanding"),
    "days_payable_outstanding": ("Số ngày trả tiền bình quân", "Days payable outstanding"),
    "dividend_yield": ("Tỷ suất cổ tức", "Dividend yield"),
    "market_cap marketCap market_cap_vnd": ("Vốn hóa thị trường", "Market capitalization"),
    "shares": ("Số cổ phiếu lưu hành", "Shares outstanding"),
    "net_interest_margin": ("Biên lãi ròng", "Net interest margin"),
    "cir": ("Tỷ lệ chi phí trên thu nhập", "Cost-to-income ratio"),
    "car": ("Hệ số an toàn vốn", "Capital adequacy ratio"),
    "casa_ratio": ("Tỷ lệ tiền gửi không kỳ hạn", "Current and savings account ratio"),
    "npl": ("Tỷ lệ nợ xấu", "Non-performing loan ratio"),
    "ldr": ("Tỷ lệ cho vay trên tiền gửi", "Loan-to-deposit ratio"),
    "loans_growth": ("Tăng trưởng tín dụng", "Loan growth"),
    "deposit_growth": ("Tăng trưởng tiền gửi", "Deposit growth"),
    "date": ("Ngày", "Observation date"),
    "tradingDate trading_date time": ("Ngày giao dịch", "Trading date"),
    "open open_vnd": ("Giá mở cửa", "Opening price"),
    "high high_vnd": ("Giá cao nhất", "High price"),
    "low low_vnd": ("Giá thấp nhất", "Low price"),
    "value": ("Giá trị", "Observed value"),
    "unit": ("Đơn vị", "Unit of measure"),
    "close close_vnd": ("Giá đóng cửa", "Closing price"),
    "openIndex open_points": ("Điểm mở cửa", "Opening index level"),
    "highestIndex high_points": ("Điểm cao nhất", "Highest index level"),
    "lowestIndex low_points": ("Điểm thấp nhất", "Lowest index level"),
    "closeIndex close_points": ("Điểm đóng cửa", "Closing index level"),
    "indexChange change_points": ("Thay đổi điểm số", "Index point change"),
    "percentIndexChange dailyPriceChangePercent change_pct": ("Tỷ lệ thay đổi trong ngày", "Daily change rate"),
    "volume accumulatedVolume totalVolume": ("Khối lượng giao dịch", "Trading volume"),
    "accumulatedValue totalValue value_vnd": ("Giá trị giao dịch", "Trading value"),
    "vnindex vnindex_points": ("Điểm VN-Index", "VN-Index level"),
    "ema50 ema50_points": ("Trung bình động hàm mũ 50 phiên", "50-session exponential moving average"),
    "quality_status": ("Trạng thái chất lượng dữ liệu", "Data quality status"),
    "name organ_name": ("Tên doanh nghiệp tiếng Việt", "Company name in Vietnamese"),
    "name_en en_organ_name": ("Tên doanh nghiệp tiếng Anh", "Company name in English"),
    "exchange": ("Sàn giao dịch", "Stock exchange"),
    "former_exchange": ("Sàn cũ (HNX đến phiên cuối 23/12/2026)", "Former exchange (HNX until 23 Dec 2026)"),
    "board": ("Bảng niêm yết HOSE", "HOSE listing board"),
    "floor source_listing_code": ("Mã niêm yết gốc", "Source listing code"),
    "fetched_at fetched_at_utc": ("Thời gian lấy dữ liệu (UTC)", "Retrieval time (UTC)"),
    "marketPrice price_vnd": ("Giá thị trường", "Market price"),
    "ttmPe pe_ttm": ("P/E 12 tháng gần nhất", "Trailing 12-month P/E"),
    "ttmPb pb_ttm": ("P/B 12 tháng gần nhất", "Trailing 12-month P/B"),
    "ttmRoe roe_ttm_pct": ("ROE 12 tháng gần nhất", "Trailing 12-month return on equity"),
    "revenueGrowthYoy revenue_yoy_pct": ("Tăng trưởng doanh thu cùng kỳ", "Year-over-year revenue growth"),
    "npatmiGrowthYoyQm1 npatmi_yoy_qm1_pct": ("Tăng trưởng LNST cổ đông công ty mẹ cùng kỳ quý trước", "Prior quarter year-over-year growth in net profit attributable to parent owners"),
    "viSector sector": ("Tên ngành tiếng Việt", "Sector name in Vietnamese"),
    "enSector sector_en": ("Tên ngành tiếng Anh", "Sector name in English"),
    "minute": ("Phút giao dịch", "Trading minute"),
    "buy_volume": ("Khối lượng mua của khối ngoại", "Foreign buying volume"),
    "sell_volume": ("Khối lượng bán của khối ngoại", "Foreign selling volume"),
    "buy_value buy_value_vnd": ("Giá trị mua của khối ngoại", "Foreign buying value"),
    "sell_value sell_value_vnd": ("Giá trị bán của khối ngoại", "Foreign selling value"),
    "tab event_type": ("Loại sự kiện", "Event type"),
    "title": ("Tiêu đề", "Headline"),
    "nav": ("Giá trị tài sản ròng", "Net asset value"),
    "above_count": ("Số mã trên EMA50", "Tickers above EMA50"),
    "total_count": ("Tổng số mã", "Total ticker count"),
    "above_percent above_pct": ("Tỷ lệ mã trên EMA50", "Share of tickers above EMA50"),
}
LABELS = {key: pair for keys, pair in _NAMES.items() for key in keys.split()}
for level in range(1, 5):
    LABELS[f"icb_code{level}"] = (f"Mã ngành ICB cấp {level}", f"ICB level {level} code")
    LABELS[f"icb_name{level}"] = (f"Tên ngành ICB cấp {level}", f"ICB level {level} name")
for metric in ("pe", "pb"):
    for source in ("SSI", "Vietcap"):
        LABELS[f"{metric}_{source.lower()}"] = tuple(f"{name} ({source})" for name in LABELS[metric])


def variable_labels(fields):
    return {field: localized(*LABELS[field]) for field in fields}


# Stata 118 limits each variable label to 80 characters. Keep short titles
# separate from the source dictionary used for Excel and CSV.
_STATA_VI = {
    "bss221": "Phải thu khó đòi về cổ tức và lãi đến hạn chưa nhận",
    "iss130": "Lỗ và chênh lệch đánh giá theo giá trị hợp lý khi phân loại lại tài sản AFS",
    "iss158": "Lãi/lỗ toàn diện khác được chia từ công ty con, liên kết và liên doanh",
    "iss161": "Lãi/lỗ chưa chia từ đầu tư vào công ty con, liên kết và liên doanh",
    "iss168": "Dự phòng, suy giảm tài sản tài chính, xử lý nợ khó đòi và chi phí đi vay",
    "cfa4": "Lãi/lỗ tỷ giá do đánh giá lại các khoản mục tiền tệ gốc ngoại tệ",
    "cfa28": "Chi hoàn vốn góp cho chủ sở hữu và mua lại cổ phiếu đã phát hành",
    "cfb71": "Thu phát hành GTCG dài hạn đủ điều kiện tính vào vốn tự có và vay dài hạn khác",
    "cfb72": "Chi trả GTCG dài hạn đủ điều kiện tính vào vốn tự có và vay dài hạn khác",
    "cfi102": "Hoàn trả nhà đầu tư và Bộ Tài chính thặng dư vốn từ cổ phần hóa",
    "cfs169": "Lỗ đánh giá lại nợ tài chính qua kết quả kinh doanh (trước 2016)",
    "cfs175": "Lỗ đánh giá theo giá trị hợp lý khi phân loại lại tài sản AFS",
    "cfs176": "Lỗ đánh giá lại công cụ phái sinh phòng ngừa rủi ro (trước 2016)",
    "cfs180": "Lỗ thanh lý đầu tư vào công ty con, liên doanh và liên kết (trước 2016)",
    "cfs184": "Lãi đánh giá lại nợ tài chính qua kết quả kinh doanh (trước 2016)",
    "cfs186": "Hoàn nhập suy giảm giá trị tài sản tài chính AFS (trước 2016)",
    "cfs187": "Lãi đánh giá theo giá trị hợp lý khi phân loại lại tài sản AFS",
    "nob26": "Đảng, tổ chức chính trị xã hội, quản lý nhà nước, an ninh, quốc phòng và BHXH",
    "nob27": "Lao động gia đình và sản xuất hàng hóa, dịch vụ để hộ gia đình tự tiêu dùng",
    "nos292": "Chi phí tư vấn đầu tư chứng khoán, tài chính và tư vấn khác",
    "nos371": "Tài sản CTCK lưu ký tại VSD, chưa giao dịch, tự do chuyển nhượng",
    "nos398": "Tiền gửi giao dịch chứng khoán của NĐT do ngân hàng thương mại quản lý",
    "nos620": "Phải trả NĐT về tiền gửi bù trừ và thanh toán giao dịch chứng khoán",
}
_STATA_EN = {
    "isi106": "Outward reinsurance commissions and other insurance income",
    "iss144": "Gain on disposal of investments in subsidiaries, associates and joint ventures",
    "iss149": "Loss on disposal of investments in subsidiaries, associates and joint ventures",
    "iss158": "Distributed gain/loss from subsidiaries, associates and joint ventures",
    "iss161": "Undistributed gain/loss from subsidiaries, associates and joint ventures",
    "iss168": "Provisions for collateral losses, bad debts and borrowing expenses",
    "cfb60": "Change in funds from government, international and other institutions",
    "cfs143": "Investor trading deposits managed by the securities company",
    "cfs149": "Investor trading deposits managed by commercial banks (before 2016)",
    "cfs155": "Investor trading deposits managed by the securities company",
    "cfs157": "Investor trading deposits managed by commercial banks (before 2016)",
    "cfs175": "Fair value loss on reclassification of available-for-sale assets",
    "cfs180": "Loss on disposal of subsidiaries, associates and joint ventures (before 2016)",
    "cfs184": "Gain on revaluation of financial liabilities at FVTPL (before 2016)",
    "cfs187": "Fair value gain on reclassification of available-for-sale assets",
    "cfs192": "Gain on disposal of investments in subsidiaries, associates and joint ventures",
    "cfs201": "Change in financial asset borrowings and finance leases (before 2016)",
    "nos371": "Broker assets held at VSD, not yet traded, freely transferable",
    "nos372": "VSD assets not yet traded, restricted (off balance sheet)",
    "nos373": "VSD assets not yet traded, pledged as collateral (off balance sheet)",
    "nos374": "VSD assets not yet traded, frozen and in custody (off balance sheet)",
    "nos397": "Broker-managed investor trading deposits (off balance sheet)",
    "nos532": "Receivables for advances on issuers’ bond principal, interest and dividends",
    "nos553": "Dividends payable to shareholders or profits payable to capital contributors",
    "nos620": "Payables to investors for securities clearing and settlement deposits",
    "nos632": "Due from broker for domestic investor trade corrections",
    "nos633": "Due from broker for foreign investor trade corrections",
    "nos635": "Due to broker for domestic investor trade corrections",
    "nos636": "Due to broker for foreign investor trade corrections",
}
for start, manager_vi, manager_en in [(404, "CTCK", "Broker"), (407, "NHTM", "Bank"),
                                     (614, "CTCK", "Broker"), (617, "NHTM", "Bank")]:
    for i, (vi, en) in enumerate([("", ""), (" trong nước", "domestic "), (" nước ngoài", "foreign ")]):
        key = f"nos{start + i}"
        _STATA_VI[key] = f"Phải trả NĐT{vi} về tiền gửi giao dịch CK do {manager_vi} quản lý"
        suffix = " (off balance sheet)" if start < 600 else ""
        _STATA_EN[key] = f"{manager_en}-managed trading deposits due to {en}investors{suffix}"
for key, region, manager in [(601, "trong nước", "CTCK"), (602, "nước ngoài", "CTCK"),
                             (604, "trong nước", "NHTM"), (605, "nước ngoài", "NHTM")]:
    _STATA_VI[f"nos{key}"] = f"Tiền gửi giao dịch CK của NĐT {region} do {manager} quản lý"


def stata_labels(fields, labels):
    short = localized(_STATA_VI, _STATA_EN)
    result = {}
    for field in fields:
        title = labels.get(field, "")
        if len(title) > 80:
            title = short.get(field, "")
        if not title or len(title) > 80 or title.casefold() == field.casefold():
            raise ValueError(f"Missing or invalid Stata label for {field}")
        result[field] = title
    return result
