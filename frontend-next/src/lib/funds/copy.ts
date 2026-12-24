export function fundTypeLabel(value: string, lang: 'vi' | 'en'): string {
    const t = fundsCopy[lang];
    const name = value.toLowerCase();
    const type = /cổ phiếu|stock/.test(name) ? t.equity : /trái phiếu|bond/.test(name) ? t.bond : /cân bằng|balanced/.test(name) ? t.balanced : /mmf|tiền tệ/.test(name) ? t.moneyMarket : null;
    if (!type) return value;
    return lang === 'vi' ? `Quỹ ${type.toLowerCase()}` : type;
}

export const fundsCopy = {
    vi: {
        quickSearch: 'Tìm quỹ…', filters: 'Bộ lọc', reset: 'Xóa bộ lọc', sortYear: 'Lợi nhuận 1 năm', sortThree: 'LN/năm (3 năm)', sortName: 'Mã quỹ', sortManager: 'Công ty quản lý',
        eyebrow: 'THỊ TRƯỜNG QUỸ MỞ', title: 'Quỹ đầu tư',
        description: 'Theo dõi NAV và hiệu suất quỹ mở tại Việt Nam.',
        search: 'Tìm mã quỹ, tên quỹ hoặc công ty quản lý…', allTypes: 'Tất cả loại quỹ',
        manager: 'Công ty quản lý quỹ', allManagers: 'Tất cả công ty quản lý quỹ',
        funds: 'Quỹ trong danh sách', types: 'Loại quỹ', refreshed: 'Lấy dữ liệu lúc',
        name: 'Tên CCQ / Loại quỹ', issuer: 'Tổ chức phát hành', type: 'Loại quỹ', nav: 'Giá gần nhất', navAsOf: 'Theo NAV tại',
        date: 'Ngày NAV', change: 'Kỳ NAV trước', month: '1 tháng', year: 'Lợi nhuận 1 năm gần nhất',
        annualized: 'LN bình quân hàng năm (theo 3 năm)', refresh: 'Cập nhật', loading: 'Đang tải danh sách quỹ…',
        error: 'Chưa tải được giá quỹ. Vui lòng thử lại.', empty: 'Không có quỹ phù hợp.',
        stale: 'Đang hiển thị dữ liệu lưu gần nhất; nguồn chưa cập nhật lại.',
        result: 'quỹ phù hợp', equity: 'Cổ phiếu', bond: 'Trái phiếu', balanced: 'Cân bằng', moneyMarket: 'Thị trường tiền tệ',
        source: 'Nguồn: Fmarket · NAV cập nhật theo lịch công bố của từng quỹ.',
    },
    en: {
        quickSearch: 'Find funds…', filters: 'Filters', reset: 'Clear filters', sortYear: '1Y return', sortThree: '3Y annualized', sortName: 'Fund code', sortManager: 'Manager',
        eyebrow: 'VIETNAM MUTUAL FUNDS', title: 'Investment funds',
        description: 'Track published NAV and performance of Vietnamese mutual funds.',
        search: 'Search fund code, name or fund manager…', allTypes: 'All fund types',
        manager: 'Fund manager', allManagers: 'All fund managers',
        funds: 'Listed funds', types: 'Fund types', refreshed: 'Data retrieved at',
        name: 'Fund / Type', issuer: 'Fund manager', type: 'Fund type', nav: 'Latest NAV (VND/unit)', navAsOf: 'NAV as of',
        date: 'NAV date', change: 'Previous NAV', month: '1 month', year: '1-year return',
        annualized: 'Average annual return (3 years)', refresh: 'Refresh', loading: 'Loading funds…',
        error: 'Fund prices are unavailable. Please try again.', empty: 'No matching funds.',
        stale: 'Showing the last saved listing while the source refresh is unavailable.',
        result: 'matching funds', equity: 'Equity', bond: 'Bond', balanced: 'Balanced', moneyMarket: 'Money market',
        source: "Source: Fmarket · NAV follows each fund's publication schedule.",
    },
};
