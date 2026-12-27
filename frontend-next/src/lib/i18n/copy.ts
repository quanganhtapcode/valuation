/** UI copy grouped by feature. Both locales must have the same keys. */
type MessageShape<T> = T extends string ? string : { [K in keyof T]: MessageShape<T[K]> };

const vi = {
    "app_lang_about_AboutContent": {
        "platformCreator": "Người xây dựng nền tảng",
        "quangAnhBuildsProductsAndAnalysis": "Quang Anh xây dựng các sản phẩm và công cụ phân tích giúp nhà đầu tư tiếp cận dữ liệu chứng khoán Việt Nam rõ ràng, thuận tiện hơn.",
        "quangAnhProfile": "Hồ sơ Quang Anh"
    },
    "app_lang_downloads_page": {
        "downloadCategory": "Loại dữ liệu tải xuống",
        "financialReportsMetrics": "Báo cáo tài chính & chỉ số",
        "marketData": "Dữ liệu thị trường",
        "stockMetricSourceVietcapWithSSI": "Nguồn chỉ số cổ phiếu: Vietcap; lịch sử bổ sung từ SSI cho các kỳ hoặc ô còn thiếu sau khi đối chiếu cùng mã và kỳ báo cáo. Ưu tiên Vietcap khi có. PE/PB lịch sử xuất riêng thành pe_ssi, pe_vietcap, pb_ssi, pb_vietcap; cách xác định giá giữa hai nguồn có thể khác nhau. Độ phủ tùy mã và chỉ số; dữ liệu sớm nhất hiện có là 2006, chưa bảo đảm đầy đủ từ IPO.",
        "loadingFieldCatalog": "Đang tải danh mục biến…",
        "theFieldCatalogIsUnavailable": "Chưa có danh mục biến.",
        "stockMetrics": [
            "Chỉ số cổ phiếu",
            "Định giá, sinh lời, thanh khoản và chỉ số ngân hàng"
        ],
        "stockMetricsHistory": [
            "Lịch sử chỉ số cổ phiếu",
            "Chuỗi PE, PB, ROE, ROA và các chỉ số theo năm hoặc quý"
        ]
    },
    "app_lang_funds_FundsClient": {
        "sortFunds": "Sắp xếp quỹ",
        "text1y": "1 năm",
        "text3yAnn": "3 năm/năm",
        "showMoreFunds": "Xem thêm quỹ"
    },
    "app_lang_macro_page": {
        "viewChartAndDownloadData": "xem biểu đồ và tải dữ liệu",
        "selectAnIndicatorToViewIts": "Chọn một chỉ số để xem biểu đồ và dữ liệu."
    },
    "app_lang_screener_page": {
        "enGB": "vi-VN",
        "sortBy": "Sắp xếp theo",
        "sortOrder": "Thứ tự sắp xếp",
        "select25StocksForA": "Chọn 2–5 mã để đối chiếu riêng.",
        "compare": "So sánh",
        "selected": "Đã chọn",
        "marketCap": "Vốn hóa",
        "revenueYoY": "DT YoY",
        "profitYoY": "LN YoY",
        "dataSourcesTimestampsMetricGuide": "Nguồn dữ liệu, thời gian & cách đọc chỉ tiêu",
        "sourceLocallyStoredVietcapVCIData": "Nguồn: dữ liệu Vietcap/VCI lưu tại hệ thống; tỷ số và biên lợi nhuận có thể được bổ sung từ bộ dữ liệu tỷ số và tài chính. Giá trị nội tại lấy từ bộ nhớ định giá của hệ thống.",
        "priceVNDShareGrowthAndMargins": "Giá: VND/cổ phiếu. Tăng trưởng và biên lợi nhuận: %. P/E, P/B: lần. T = nghìn tỷ, B = tỷ, M = triệu VND. YoY = so với cùng kỳ năm trước. Dấu — hoặc - là thiếu dữ liệu, khác với 0.",
        "theAPIDoesNotExposeReporting": "API chưa cung cấp kỳ báo cáo và thời điểm cập nhật gốc cho từng chỉ tiêu. Thời gian nhận kết quả không phải thời gian giao dịch; kết quả có thể được lưu đệm 120 giây.",
        "guidePEPriceEarningsPer": "Cách đọc: P/E = giá / lợi nhuận mỗi cổ phiếu; P/B = giá / giá trị sổ sách mỗi cổ phiếu; ROE = lợi nhuận / vốn chủ sở hữu; biên lợi nhuận = lợi nhuận / doanh thu; tăng trưởng YoY = (kỳ này / cùng kỳ − 1) × 100%. Cách chọn kỳ và mẫu số cụ thể theo nguồn dữ liệu.",
        "screenResponseReceivedAt": "Nhận kết quả bộ lọc lúc",
        "refreshing": " · Đang cập nhật",
        "refreshFailedPreviousDataMayRemain": " · Cập nhật thất bại; dữ liệu trước đó có thể còn hiển thị",
        "sortLabels": {
            "market_cap": "Vốn hóa",
            "upside_pct": "Tiềm năng tăng",
            "pe": "P/E",
            "pb": "P/B",
            "roe": "ROE",
            "price": "Giá",
            "daily_change": "Thay đổi giá",
            "revenue_growth": "Tăng trưởng DT",
            "net_profit_growth": "Tăng trưởng LN"
        }
    },
    "components_Downloads_MarketDownloads": {
        "downloadUnavailablePleaseTryAgain": "Chưa tải được dữ liệu. Vui lòng thử lại.",
        "downloadFailed": "Không tải được dữ liệu.",
        "marketData": "Dữ liệu thị trường",
        "downloadPricesValuationsCompaniesFundsAnd": "Tải lịch sử giá, định giá, danh mục doanh nghiệp, dữ liệu quỹ và nhiều bộ dữ liệu khác dưới dạng CSV, Excel hoặc Stata.",
        "couldNotLoadTheCatalog": "Chưa tải được danh mục.",
        "retry": "Thử lại",
        "loadingDatasets": "Đang tải danh mục…",
        "dataset": "Bộ dữ liệu",
        "unavailable": " — chưa có dữ liệu",
        "format": "Định dạng",
        "from": "Từ ngày",
        "to": "Đến ngày",
        "symbolsSeparatedByCommas": "Mã, cách nhau bằng dấu phẩy",
        "blankForAll": " (để trống để lấy tất cả)",
        "source": "Nguồn: ",
        "leaveDatesBlankForAllAvailable": "Để trống ngày để lấy toàn bộ lịch sử hiện có.",
        "latestSnapshotNotAHistoricalSeries": "Bản dữ liệu mới nhất, không phải chuỗi lịch sử.",
        "exportedColumns": "Các cột trong tệp",
        "preparing": "Đang tạo tệp…",
        "downloadMarketData": "↓ Tải dữ liệu thị trường",
        "upTo100000RowsPer": "Tối đa 100.000 dòng/tệp. Không cắt bớt dữ liệu khi vượt giới hạn.",
        "downloadedRows": "Đã tải {count} dòng dữ liệu.",
        "downloadedDataset": "Đã tải tệp dữ liệu."
    },
    "components_EarningsSeason_EarningsSeason": {
        "newsSignals24h": "Tín hiệu tin tức · 24h",
        "lastAvailable": "Dữ liệu gần nhất",
        "updated": "Cập nhật",
        "readTheOriginalArticleForDetails": "Xem bài gốc để đọc chi tiết.",
        "readOriginalArticle": "Đọc bài gốc",
        "sources": "Nguồn",
        "newsUpdate": "Tin nổi bật {index}"
    },
    "components_Funds_FundsComparison": {
        "fundComparisonChart": "Biểu đồ so sánh quỹ",
        "all": "Tất cả",
        "loadingNAVHistory": "Đang tải lịch sử NAV…",
        "from": "Từ",
        "to": "Đến",
        "reset": "Đặt lại",
        "enUS": "vi-VN",
        "year": "/ năm",
        "remove": "Bỏ chọn",
        "navChangeRebasedTo0At": "Thay đổi NAV (%), cùng mốc bắt đầu = 0%. Giữa các kỳ công bố dùng NAV gần nhất; khoảng so sánh là phần lịch sử chung. CAGR được quy đổi theo năm từ NAV trong khoảng ngày đang xem.",
        "notEnoughSharedHistoryForThis": "Không đủ lịch sử chung cho khoảng thời gian này.",
        "selectFundsToCompare": "Chọn quỹ phía dưới để so sánh.",
        "insufficientNAVHistory": "Chưa có đủ lịch sử NAV:",
        "unableToLoad": "Không tải được dữ liệu:",
        "fundListing": "danh sách quỹ",
        "retry": "Thử lại",
        "selectFunds": "Chọn quỹ so sánh",
        "searchComparisonFunds": "Tìm quỹ so sánh",
        "searchFunds": "Tìm mã hoặc tên quỹ…",
        "fundType": "Loại quỹ",
        "allFundTypes": "Tất cả loại quỹ",
        "fundManager": "Công ty quản lý",
        "allManagers": "Tất cả công ty",
        "noMatchingFunds": "Không có quỹ phù hợp."
    },
    "components_StockDetail_BankLoanBreakdown": {
        "title": "Cơ cấu cho vay",
        "byIndustry": "Cho vay theo ngành",
        "quality": "Chất lượng nợ vay",
        "loading": "Đang tải dữ liệu thuyết minh…",
        "empty": "Không có dữ liệu cho vay trong thuyết minh",
        "year": "Năm"
    },
    "components_HeroIndexCard_IndexHistoryModal": {
        "title": "Lịch sử {index}",
        "file": "LichSu",
        "close": "Đóng",
        "period": "Khoảng thời gian",
        "exportCsv": "Tải CSV",
        "date": "Ngày",
        "change": "Thay đổi",
        "price": "Giá",
        "matched": "GD khớp lệnh",
        "negotiated": "GD thỏa thuận",
        "breadth": "CK Tăng giảm",
        "value": "Giá trị",
        "closePrice": "Đóng cửa",
        "high": "Cao nhất",
        "low": "Thấp nhất",
        "volume": "KLGD (CP)",
        "turnover": "GTGD (Triệu)",
        "breadthShort": "T/Đ/G",
        "loading": "Đang tải dữ liệu...",
        "empty": "Không có dữ liệu",
        "csv": [
            "Ngày",
            "Giá trị thay đổi",
            "% thay đổi",
            "Đóng cửa",
            "Cao nhất",
            "Thấp nhất",
            "KLGD khớp lệnh",
            "GTGD khớp lệnh (Triệu)",
            "KLGD thỏa thuận",
            "GTGD thỏa thuận (Triệu)",
            "Mã Tăng",
            "Mã Đứng",
            "Mã Giảm"
        ]
    },
    "components_NewsSection": {
        "empty": "Chưa có tin tức mới.",
        "source": "Tổng hợp"
    },
    "components_Indicators": {
        "label": "Chỉ báo",
        "volume": "MA khối lượng",
        "upper": "BB trên",
        "lower": "BB dưới",
        "signal": "Tín hiệu",
        "hints": {
            "ma": "Giá đóng cửa trung bình {count} phiên",
            "ema": "Trung bình {count} phiên, ưu tiên giá gần đây",
            "bollinger": "MA20 và hai dải cách 2 độ lệch chuẩn",
            "volume": "Khối lượng trung bình 20 phiên",
            "rsi": "RSI 14 phiên, trên 70 là quá mua, dưới 30 là quá bán",
            "macd": "MACD 12, 26, 9"
        }
    },
    "components_StockDetail_TradingViewChart": {
        "loading": "Đang tải…",
        "empty": "Không có dữ liệu giá lịch sử"
    },
    "components_StockDetail_VciNewsFeed": {
        "event": "Sự kiện",
        "perShare": "đ/CP",
        "events": {
            "DIV": "Cổ tức tiền mặt",
            "ISS": "Phát hành cổ phần",
            "DDIND": "GD Cá nhân NB",
            "DDINS": "GD Tổ chức NB",
            "DDRP": "Báo cáo",
            "AGME": "ĐHĐCĐ",
            "AGMR": "Kết quả ĐHĐCĐ",
            "EGME": "ĐHĐCĐ bất thường",
            "AIS": "Niêm yết bổ sung",
            "MA": "M&A",
            "NLIS": "Niêm yết mới",
            "SUSP": "Tạm ngừng GD",
            "OTHE": "Sự kiện khác"
        }
    },
    "components_StockDetail_KeyStatsTable": {
        "metric": "Chỉ tiêu",
        "value": "Giá trị",
        "period": "Kỳ báo cáo",
        "sections": {
            "overview": "Tổng quan",
            "income": "Thu nhập & Biên lợi nhuận",
            "eps": "EPS",
            "cashflow": "Dòng tiền",
            "balance": "Bảng cân đối",
            "ratios": "Tỷ số"
        }
    },
    "components_StockDetail_ValuationTab": {
        "downloadExcel": "Tải Excel",
        "exporting": "Đang tạo file…",
        "bear": "Thận trọng",
        "base": "Cơ sở",
        "bull": "Lạc quan",
        "growth": "Tăng trưởng",
        "versusPrice": "So với giá",
        "notApplicable": "Không áp dụng",
        "sectorWeights": "Trọng số theo ngành. Bỏ chọn mô hình để loại khỏi kết quả.",
        "equalWeights": "Trọng số chia đều cho các mô hình được chọn.",
        "recalculate": "Giả định đã đổi. Bấm Tính lại để cập nhật kết quả.",
        "calculate": "Tính lại",
        "calculating": "Đang tính…",
        "howCalculated": "Cách tính và giả định",
        "exportMissing": "Chưa có dữ liệu định giá để xuất. Vui lòng bấm Tính lại trước.",
        "exportFailed": "Lỗi xuất báo cáo: "
    },
    "components_Navbar": {
        "language": "Ngôn ngữ",
        "appearance": "Giao diện"
    },
    "components_StockList": {
        "title": "Cổ phiếu Việt Nam",
        "accent": "theo ngành",
        "seoTitle": "Danh Sách Mã Cổ Phiếu Việt Nam Theo Ngành | HOSE, UPCOM",
        "seoDescription": "Danh sách mã cổ phiếu trên thị trường chứng khoán Việt Nam theo ngành, kèm tên công ty, sàn giao dịch và trang phân tích từng mã.",
        "intro": "{count} mã trong {sectors} ngành. Tìm nhanh hoặc bấm vào ngành để xem.",
        "search": "Tìm theo mã hoặc tên công ty",
        "loading": "Đang tải danh sách…",
        "failed": "Chưa tải được danh sách. Bạn thử gõ lại nhé.",
        "empty": "Không tìm thấy mã nào",
        "found": "{count} kết quả",
        "tooMany": "{count} kết quả, hiển thị {limit} mã đầu tiên",
        "other": "Khác",
    },
    "components_StockSummary": {
        "title": "Tổng quan cổ phiếu {symbol}",
        "asOf": "Số liệu lúc {time} (giờ Việt Nam)",
        "price": "Giá gần nhất", "marketCap": "Vốn hóa", "margin": "Biên lợi nhuận ròng",
        "priceUnit": "đồng", "capUnit": "tỷ đồng",
        "peers": "Cổ phiếu cùng ngành {sector}",
        "all": "Xem tất cả mã theo ngành",
    },
    "components_EconomicCalendar": {
        "views": { "company": "Doanh nghiệp", "economic": "Kinh tế" },
        "viewLabel": "Loại lịch",
        "countryLabel": "Quốc gia",
        "highOnly": "Quan trọng",
        "high": "Quan trọng",
        "previousMonth": "Tháng trước",
        "nextMonth": "Tháng sau",
        "earlier": "Xem {count} ngày trước đó",
        "more": "Thêm {count} chỉ số",
        "less": "Thu gọn",
        "today": "Hôm nay",
        "monthStyle": "2-digit",
        "empty": "Chưa có lịch công bố phù hợp trong tháng này.",
        "failed": "Chưa tải được lịch kinh tế.",
        "retry": "Thử lại",
        "note": "Giờ Việt Nam, lịch có thể thay đổi. Số liệu Việt Nam từ Cục Thống kê, không có dự báo. Dự báo và số liệu nước ngoài từ TradingView.",
        "sources": "Lịch công bố",
        "forecast": "Dự báo",
        "actual": "Thực tế",
        "previous": "Kỳ trước",
        "above": "Cao hơn dự báo",
        "below": "Thấp hơn dự báo",
        "countries": {
            "all": "Tất cả",
            "vn": "Việt Nam",
            "us": "Mỹ",
            "eu": "Khu vực euro",
            "cn": "Trung Quốc",
            "jp": "Nhật Bản",
            "gb": "Anh",
            "kr": "Hàn Quốc"
        },
        "types": {
            "cpi": "Lạm phát (CPI)",
            "gdp": "GDP",
            "iip": "Sản xuất công nghiệp",
            "retail": "Doanh số bán lẻ",
            "trade": "Xuất nhập khẩu",
            "rate": "Lãi suất điều hành",
            "jobs": "Việc làm",
            "pmi": "PMI chính thức",
            "fomc": "Lãi suất Fed, cận trên",
            "ppi": "Giá sản xuất (PPI)",
            "pce": "Lạm phát PCE",
            "gdp_advance": "GDP lần 1",
            "gdp_second": "GDP lần 2",
            "gdp_third": "GDP lần 3"
        },
        "units": {
            "": "{value}",
            "%": "{value}%",
            "K": "{value}K",
            "$B": "{value} tỷ"
        },
        "figures": {
            "rate": "Lãi suất",
            "rate_1y": "LPR 1 năm",
            "rate_5y": "LPR 5 năm",
            "yoy": "So với cùng kỳ",
            "mom": "So với tháng trước",
            "qoq": "So với quý trước",
            "core_yoy": "Lõi, so với cùng kỳ",
            "core_mom": "Lõi, so với tháng trước",
            "quarter_yoy": "Cả quý, so với cùng kỳ",
            "income_mom": "Thu nhập cá nhân theo tháng",
            "spending_mom": "Chi tiêu cá nhân theo tháng",
            "payrolls": "Việc làm mới, nghìn",
            "unemployment": "Tỷ lệ thất nghiệp",
            "wages_yoy": "Lương so với cùng kỳ",
            "ex_autos_mom": "Trừ ô tô, theo tháng",
            "balance": "Cán cân, USD",
            "exports_yoy": "Xuất khẩu so với cùng kỳ",
            "growth_annualized": "Theo quý, quy năm",
            "manufacturing": "Sản xuất",
            "non_manufacturing": "Phi sản xuất"
        }
    },
    "components_HeroIndexCard_HeroIndexCard": {
        "referencePrice": "Giá tham chiếu",
        "hnxDiscontinued": "Ngừng tính từ 28/12/2026, khi cổ phiếu niêm yết HNX chuyển sang HOSE. Biểu đồ chỉ còn dữ liệu lịch sử.",
        "indexHistory": "Lịch sử chỉ số",
        "trillion": "N.Tỷ",
        "billion": "Tỷ",
        "loadingHistory": "Đang tải lịch sử…",
        "earlierHistoryIsUnavailable": "Chưa tải được đoạn lịch sử trước.",
        "chartDataIsUnavailable": "Chưa tải được dữ liệu biểu đồ.",
        "retry": "Thử lại"
    },
    "components_Macro_MacroHistoryModal": {
        "unit": "Đơn vị",
        "indicator": "Chỉ tiêu",
        "oneYear": "1 năm"
    },
    "components_Macro_macroData": {
        "enGB": "vi-VN"
    },
    "components_Screener_StockComparison": {
        "unableToLoadComparison": "Không tải được dữ liệu so sánh.",
        "metric": "Chỉ tiêu",
        "enUS": "vi-VN",
        "stockComparison": "So sánh cổ phiếu",
        "selected": "Đã chọn",
        "closeComparison": "Đóng so sánh",
        "compareSelected": "So sánh đã chọn",
        "remove": "Bỏ",
        "selectOneMoreStockToCompare": "Chọn thêm một mã để so sánh.",
        "blueHighestAmberLowestInYour": "Xanh: cao nhất · Vàng: thấp nhất trong nhóm đã chọn. Màu không biểu thị tốt/xấu.",
        "retry": "Thử lại",
        "loading": "Đang tải…",
        "unavailable": "Không có dữ liệu: ",
        "stockNumber": "Cổ phiếu {index}",
        "metricLabels": {
            "marketPrice": "Giá",
            "marketCap": "Vốn hóa (tỷ VND)",
            "ttmPe": "P/E",
            "ttmPb": "P/B",
            "ttmRoe": "ROE",
            "netMargin": "Biên lợi nhuận ròng",
            "grossMargin": "Biên lợi nhuận gộp",
            "revenueGrowthYoy": "Tăng trưởng doanh thu YoY",
            "npatmiGrowthYoyQm1": "Tăng trưởng lợi nhuận YoY"
        }
    },
    "components_Sidebar_CryptoPrices": {
        "exchange": "Sàn",
        "buy": "Mua",
        "sell": "Bán",
        "comparedWithPreviousUpdate": "So với lần cập nhật trước",
        "cashRateDated": "Tiền mặt, tỷ giá ngày",
        "cashRate": "Tỷ giá tiền mặt",
        "cashUSD": "USD tự do"
    },
    "components_StockDetail_BankingPeerTable": {
        "quarter": "Quý",
        "year": "Năm",
        "comparisonPeriod": "Kỳ so sánh"
    },
    "components_StockDetail_FinancialsTab": {
        "unitVNDBn": "Đơn vị: tỷ VND",
        "unitVNDTn": "Đơn vị: nghìn tỷ VND"
    },
    "components_StockDetail_HoldersTab": {
        "institutional": "Cổ đông tổ chức",
        "regularShareholders": "Cổ đông cá nhân",
        "loadingHolders": "Đang tải cổ đông...",
        "unableToLoadHoldersData": "Không thể tải dữ liệu cổ đông",
        "holders": "Cổ đông",
        "shareholderType": "Loại cổ đông",
        "downloadAllShareholders": "Tải danh sách cổ đông",
        "manager": "Cổ đông",
        "sharesOwned": "Số cổ phiếu",
        "currentValue": "Giá trị hiện tại",
        "ownership": "Sở hữu (%)",
        "updatedAt": "Ngày cập nhật",
        "noDataForThisSection": "Chưa có dữ liệu."
    },
    "components_StockDetail_TechnicalChart": {
        "signal": "Tín hiệu (9)",
        "weeklyThrough": "Theo tuần đến",
        "dailyThrough": "Theo ngày đến",
        "indicator": "Chỉ báo",
        "notEnoughHistory": "Chưa đủ lịch sử giá cho chỉ báo này."
    },
    "components_StockDetail_TechnicalTab": {
        "timeframe": "Khung thời gian",
        "neutral": "Trung lập",
        "level": "Mức giá",
        "rResistanceSSupportPivotPivot": "R: Kháng cự · S: Hỗ trợ · Pivot: Điểm xoay",
        "strongBuy": "Mua mạnh",
        "buy": "Mua",
        "strongSell": "Bán mạnh",
        "sell": "Bán"
    },
    "components_StockPageShell": {
        "opening": "Đang mở {symbol}"
    }
} as const;

const en = {
    "app_lang_about_AboutContent": {
        "platformCreator": "Platform creator",
        "quangAnhBuildsProductsAndAnalysis": "Quang Anh builds products and analysis tools that make Vietnamese stock-market data clearer and more accessible to investors.",
        "quangAnhProfile": "Quang Anh profile"
    },
    "app_lang_downloads_page": {
        "downloadCategory": "Download category",
        "financialReportsMetrics": "Financial reports & metrics",
        "marketData": "Market data",
        "stockMetricSourceVietcapWithSSI": "Stock metric source: Vietcap, with SSI backfilling missing historical periods or values after matching the same ticker and reporting period. Vietcap takes priority. Historical PE/PB are exported separately as pe_ssi, pe_vietcap, pb_ssi, pb_vietcap; source valuation price conventions may differ. Coverage varies by ticker and metric; available history starts in 2006 and may not cover every ticker from IPO.",
        "loadingFieldCatalog": "Loading field catalog…",
        "theFieldCatalogIsUnavailable": "The field catalog is unavailable.",
        "stockMetrics": [
            "Stock metrics",
            "Valuation, profitability, liquidity, and banking metrics"
        ],
        "stockMetricsHistory": [
            "Stock metric history",
            "PE, PB, ROE, ROA, and other annual or quarterly metric history"
        ]
    },
    "app_lang_funds_FundsClient": {
        "sortFunds": "Sort funds",
        "text1y": "1Y",
        "text3yAnn": "3Y ann.",
        "showMoreFunds": "Show more funds"
    },
    "app_lang_macro_page": {
        "viewChartAndDownloadData": "view chart and download data",
        "selectAnIndicatorToViewIts": "Select an indicator to view its chart and data."
    },
    "app_lang_screener_page": {
        "enGB": "en-GB",
        "sortBy": "Sort by",
        "sortOrder": "Sort order",
        "select25StocksForA": "Select 2–5 stocks for a focused comparison.",
        "compare": "Compare",
        "selected": "Selected",
        "marketCap": "Market cap",
        "revenueYoY": "Revenue YoY",
        "profitYoY": "Profit YoY",
        "dataSourcesTimestampsMetricGuide": "Data sources, timestamps & metric guide",
        "sourceLocallyStoredVietcapVCIData": "Source: locally stored Vietcap/VCI data; ratios and margins may be supplemented from ratio and financial datasets. Intrinsic values come from the valuation cache.",
        "priceVNDShareGrowthAndMargins": "Price: VND/share. Growth and margins: %. P/E and P/B: multiples. T = trillion, B = billion, M = million VND. YoY = year over year. — or - indicates missing data, distinct from zero.",
        "theAPIDoesNotExposeReporting": "The API does not expose reporting periods or original update timestamps per metric. Receipt time is not trade time; results may be cached for 120 seconds.",
        "guidePEPriceEarningsPer": "Guide: P/E = price / earnings per share; P/B = price / book value per share; ROE = profit / equity; margin = profit / revenue; YoY growth = (current / prior-year period − 1) × 100%. Exact periods and denominator conventions follow the data source.",
        "screenResponseReceivedAt": "Screen response received at",
        "refreshing": " · Refreshing",
        "refreshFailedPreviousDataMayRemain": " · Refresh failed; previous data may remain visible",
        "sortLabels": {
            "market_cap": "Market Cap",
            "upside_pct": "Upside %",
            "pe": "P/E",
            "pb": "P/B",
            "roe": "ROE",
            "price": "Price",
            "daily_change": "Daily Chg",
            "revenue_growth": "Rev Growth",
            "net_profit_growth": "NP Growth"
        }
    },
    "components_Downloads_MarketDownloads": {
        "downloadUnavailablePleaseTryAgain": "Download unavailable. Please try again.",
        "downloadFailed": "Download failed.",
        "marketData": "Market data",
        "downloadPricesValuationsCompaniesFundsAnd": "Download prices, valuations, companies, funds and other datasets as CSV, Excel or Stata.",
        "couldNotLoadTheCatalog": "Could not load the catalog.",
        "retry": "Retry",
        "loadingDatasets": "Loading datasets…",
        "dataset": "Dataset",
        "unavailable": " — unavailable",
        "format": "Format",
        "from": "From",
        "to": "To",
        "symbolsSeparatedByCommas": "Symbols, separated by commas",
        "blankForAll": " (blank for all)",
        "source": "Source: ",
        "leaveDatesBlankForAllAvailable": "Leave dates blank for all available history.",
        "latestSnapshotNotAHistoricalSeries": "Latest snapshot, not a historical series.",
        "exportedColumns": "Exported columns",
        "preparing": "Preparing…",
        "downloadMarketData": "↓ Download market data",
        "upTo100000RowsPer": "Up to 100,000 rows per file. Oversized exports are never truncated.",
        "downloadedRows": "Downloaded {count} rows.",
        "downloadedDataset": "Downloaded the dataset."
    },
    "components_EarningsSeason_EarningsSeason": {
        "newsSignals24h": "News signals · 24h",
        "lastAvailable": "Last available",
        "updated": "Updated",
        "readTheOriginalArticleForDetails": "Read the original article for details.",
        "readOriginalArticle": "Read original article",
        "sources": "Sources",
        "newsUpdate": "News update {index}"
    },
    "components_Funds_FundsComparison": {
        "fundComparisonChart": "Fund comparison chart",
        "all": "All",
        "loadingNAVHistory": "Loading NAV history…",
        "from": "From",
        "to": "To",
        "reset": "Reset",
        "enUS": "en-US",
        "year": "/ year",
        "remove": "Remove",
        "navChangeRebasedTo0At": "NAV change (%), rebased to 0% at a shared start. Latest published NAV is carried between dates; comparison uses the shared history window. CAGR annualizes NAV change over the visible dates.",
        "notEnoughSharedHistoryForThis": "Not enough shared history for this period.",
        "selectFundsToCompare": "Select funds to compare.",
        "insufficientNAVHistory": "Insufficient NAV history:",
        "unableToLoad": "Unable to load:",
        "fundListing": "fund listing",
        "retry": "Retry",
        "selectFunds": "Select funds",
        "searchComparisonFunds": "Search comparison funds",
        "searchFunds": "Search funds…",
        "fundType": "Fund type",
        "allFundTypes": "All fund types",
        "fundManager": "Fund manager",
        "allManagers": "All managers",
        "noMatchingFunds": "No matching funds."
    },
    "components_StockDetail_BankLoanBreakdown": {
        "title": "Loan breakdown",
        "byIndustry": "Loans by industry",
        "quality": "Loan quality",
        "loading": "Loading loan data…",
        "empty": "No loan data in the financial notes",
        "year": "Year"
    },
    "components_HeroIndexCard_IndexHistoryModal": {
        "title": "{index} history",
        "file": "History",
        "close": "Close",
        "period": "Time range",
        "exportCsv": "Export CSV",
        "date": "Date",
        "change": "Change",
        "price": "Price",
        "matched": "Matched trades",
        "negotiated": "Negotiated trades",
        "breadth": "Market breadth",
        "value": "Value",
        "closePrice": "Close",
        "high": "High",
        "low": "Low",
        "volume": "Volume (shares)",
        "turnover": "Value (VND m)",
        "breadthShort": "Up/Flat/Down",
        "loading": "Loading data...",
        "empty": "No data",
        "csv": [
            "Date",
            "Change",
            "% change",
            "Close",
            "High",
            "Low",
            "Matched volume",
            "Matched value (VND m)",
            "Negotiated volume",
            "Negotiated value (VND m)",
            "Advances",
            "Unchanged",
            "Declines"
        ]
    },
    "components_NewsSection": {
        "empty": "No news yet.",
        "source": "News"
    },
    "components_Indicators": {
        "label": "Indicators",
        "volume": "Volume MA",
        "upper": "BB upper",
        "lower": "BB lower",
        "signal": "Signal",
        "hints": {
            "ma": "Average close over {count} sessions",
            "ema": "{count}-session average weighted to recent closes",
            "bollinger": "MA20 with bands two standard deviations away",
            "volume": "Average volume over 20 sessions",
            "rsi": "14-session RSI; above 70 is overbought, below 30 oversold",
            "macd": "MACD 12, 26, 9"
        }
    },
    "components_StockDetail_TradingViewChart": {
        "loading": "Loading…",
        "empty": "No price history available"
    },
    "components_StockDetail_VciNewsFeed": {
        "event": "Event",
        "perShare": "VND/share",
        "events": {
            "DIV": "Cash dividend",
            "ISS": "Share issuance",
            "DDIND": "Insider trade (individual)",
            "DDINS": "Insider trade (institution)",
            "DDRP": "Report",
            "AGME": "AGM",
            "AGMR": "AGM results",
            "EGME": "EGM",
            "AIS": "Additional listing",
            "MA": "M&A",
            "NLIS": "New listing",
            "SUSP": "Trading halt",
            "OTHE": "Other event"
        }
    },
    "components_StockDetail_KeyStatsTable": {
        "metric": "Metric",
        "value": "Value",
        "period": "Reporting period",
        "sections": {
            "overview": "Overview",
            "income": "Income & Margins",
            "eps": "EPS",
            "cashflow": "Cash Flow",
            "balance": "Balance Sheet",
            "ratios": "Ratios"
        }
    },
    "components_StockDetail_ValuationTab": {
        "downloadExcel": "Download Excel",
        "exporting": "Preparing file…",
        "bear": "Bear",
        "base": "Base",
        "bull": "Bull",
        "growth": "Growth",
        "versusPrice": "vs price",
        "notApplicable": "Not applicable",
        "sectorWeights": "Weights follow the sector. Untick a model to leave it out.",
        "equalWeights": "Weights are split equally across the selected models.",
        "recalculate": "Assumptions changed. Select Recalculate to update the result.",
        "calculate": "Recalculate",
        "calculating": "Calculating…",
        "howCalculated": "Method and assumptions",
        "exportMissing": "There is no valuation to export yet. Select Recalculate first.",
        "exportFailed": "Report export failed: "
    },
    "components_Navbar": {
        "language": "Language",
        "appearance": "Appearance"
    },
    "components_StockList": {
        "title": "Vietnam stocks",
        "accent": "by sector",
        "seoTitle": "Vietnam Stock List by Sector | HOSE, UPCOM Tickers",
        "seoDescription": "Vietnamese stock tickers grouped by sector, with company names, exchanges, and an analysis page for each stock.",
        "intro": "{count} tickers in {sectors} sectors. Search, or open a sector to browse.",
        "search": "Search by ticker or company name",
        "loading": "Loading the list…",
        "failed": "The list could not be loaded. Try typing again.",
        "empty": "No matching tickers",
        "found": "Results: {count}",
        "tooMany": "{count} results, showing the first {limit}",
        "other": "Other",
    },
    "components_StockSummary": {
        "title": "{symbol} stock overview",
        "asOf": "Figures as of {time} (Vietnam time)",
        "price": "Latest price", "marketCap": "Market cap", "margin": "Net profit margin",
        "priceUnit": "VND", "capUnit": "billion VND",
        "peers": "Other {sector} stocks",
        "all": "See all tickers by sector",
    },
    "components_EconomicCalendar": {
        "views": { "company": "Companies", "economic": "Economy" },
        "viewLabel": "Calendar type",
        "countryLabel": "Country",
        "highOnly": "High impact",
        "high": "High impact",
        "previousMonth": "Previous month",
        "nextMonth": "Next month",
        "earlier": "Show {count} earlier days",
        "more": "{count} more figures",
        "less": "Show less",
        "today": "Today",
        "monthStyle": "short",
        "empty": "No matching releases this month.",
        "failed": "The economic calendar could not be loaded.",
        "retry": "Retry",
        "note": "Vietnam time; dates may change. Vietnamese figures come from NSO and have no forecasts. Forecasts and foreign figures come from TradingView.",
        "sources": "Release dates",
        "forecast": "Forecast",
        "actual": "Actual",
        "previous": "Previous",
        "above": "Above forecast",
        "below": "Below forecast",
        "countries": {
            "all": "All",
            "vn": "Vietnam",
            "us": "US",
            "eu": "Euro area",
            "cn": "China",
            "jp": "Japan",
            "gb": "UK",
            "kr": "South Korea"
        },
        "types": {
            "cpi": "Inflation (CPI)",
            "gdp": "GDP",
            "iip": "Industrial production",
            "retail": "Retail sales",
            "trade": "Trade",
            "rate": "Policy rate",
            "jobs": "Jobs",
            "pmi": "Official PMI",
            "fomc": "Fed rate, upper bound",
            "ppi": "Producer prices (PPI)",
            "pce": "PCE inflation",
            "gdp_advance": "GDP, advance",
            "gdp_second": "GDP, second estimate",
            "gdp_third": "GDP, third estimate"
        },
        "units": {
            "": "{value}",
            "%": "{value}%",
            "K": "{value}K",
            "$B": "{value}B"
        },
        "figures": {
            "rate": "Rate",
            "rate_1y": "1-year LPR",
            "rate_5y": "5-year LPR",
            "yoy": "Year on year",
            "mom": "Month on month",
            "qoq": "Quarter on quarter",
            "core_yoy": "Core, year on year",
            "core_mom": "Core, month on month",
            "quarter_yoy": "Full quarter, year on year",
            "income_mom": "Personal income, monthly",
            "spending_mom": "Personal spending, monthly",
            "payrolls": "New jobs, thousands",
            "unemployment": "Unemployment rate",
            "wages_yoy": "Wages, year on year",
            "ex_autos_mom": "Excluding autos, monthly",
            "balance": "Balance, USD",
            "exports_yoy": "Exports, year on year",
            "growth_annualized": "Quarterly, annualized",
            "manufacturing": "Manufacturing",
            "non_manufacturing": "Non-manufacturing"
        }
    },
    "components_HeroIndexCard_HeroIndexCard": {
        "referencePrice": "Reference price",
        "hnxDiscontinued": "Discontinued on 28 Dec 2026, when HNX-listed shares moved to HOSE. The chart shows historical data only.",
        "indexHistory": "Index history",
        "trillion": "tn",
        "billion": "bn",
        "loadingHistory": "Loading history…",
        "earlierHistoryIsUnavailable": "Earlier history is unavailable.",
        "chartDataIsUnavailable": "Chart data is unavailable.",
        "retry": "Retry"
    },
    "components_Macro_MacroHistoryModal": {
        "unit": "Unit",
        "indicator": "Indicator",
        "oneYear": "1 year"
    },
    "components_Macro_macroData": {
        "enGB": "en-GB"
    },
    "components_Screener_StockComparison": {
        "unableToLoadComparison": "Unable to load comparison.",
        "metric": "Metric",
        "enUS": "en-US",
        "stockComparison": "Stock comparison",
        "selected": "Selected",
        "closeComparison": "Close comparison",
        "compareSelected": "Compare selected",
        "remove": "Remove",
        "selectOneMoreStockToCompare": "Select one more stock to compare.",
        "blueHighestAmberLowestInYour": "Blue: highest · Amber: lowest in your selection. Colors are not quality ratings.",
        "retry": "Retry",
        "loading": "Loading…",
        "unavailable": "Unavailable: ",
        "stockNumber": "Stock {index}",
        "metricLabels": {
            "marketPrice": "Price",
            "marketCap": "Market cap (bn VND)",
            "ttmPe": "P/E",
            "ttmPb": "P/B",
            "ttmRoe": "ROE",
            "netMargin": "Net margin",
            "grossMargin": "Gross margin",
            "revenueGrowthYoy": "Revenue growth YoY",
            "npatmiGrowthYoyQm1": "Profit growth YoY"
        }
    },
    "components_Sidebar_CryptoPrices": {
        "exchange": "Exchange",
        "buy": "Buy",
        "sell": "Sell",
        "comparedWithPreviousUpdate": "Compared with previous update",
        "cashRateDated": "Cash rate dated",
        "cashRate": "Cash rate",
        "cashUSD": "Cash USD"
    },
    "components_StockDetail_BankingPeerTable": {
        "quarter": "Quarter",
        "year": "Year",
        "comparisonPeriod": "Comparison period"
    },
    "components_StockDetail_FinancialsTab": {
        "unitVNDBn": "Unit: VND bn",
        "unitVNDTn": "Unit: VND tn"
    },
    "components_StockDetail_HoldersTab": {
        "institutional": "Institutional",
        "regularShareholders": "Regular Shareholders",
        "loadingHolders": "Loading holders...",
        "unableToLoadHoldersData": "Unable to load holders data",
        "holders": "Holders",
        "shareholderType": "Shareholder type",
        "downloadAllShareholders": "Download all shareholders",
        "manager": "Manager",
        "sharesOwned": "Shares Owned",
        "currentValue": "Current Value",
        "ownership": "Ownership (%)",
        "updatedAt": "Updated At",
        "noDataForThisSection": "No data for this section."
    },
    "components_StockDetail_TechnicalChart": {
        "signal": "Signal (9)",
        "weeklyThrough": "Weekly through",
        "dailyThrough": "Daily through",
        "indicator": "Indicator",
        "notEnoughHistory": "Insufficient price history for this indicator."
    },
    "components_StockDetail_TechnicalTab": {
        "timeframe": "Technical analysis timeframe",
        "neutral": "Neutral",
        "level": "Level",
        "rResistanceSSupportPivotPivot": "R: Resistance · S: Support · Pivot: Pivot point",
        "strongBuy": "Strong buy",
        "buy": "Buy",
        "strongSell": "Strong sell",
        "sell": "Sell"
    },
    "components_StockPageShell": {
        "opening": "Opening {symbol}"
    }
} satisfies MessageShape<typeof vi>;

export const localizedCopy = { vi, en };
