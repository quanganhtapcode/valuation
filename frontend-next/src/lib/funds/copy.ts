import type { Lang } from '@/lib/i18n/translations';

export function fundTypeLabel(value: string, lang: Lang): string {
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
    cn: {
        quickSearch: '搜索基金…', filters: '筛选', reset: '清除筛选', sortYear: '1 年收益率', sortThree: '3 年年化', sortName: '基金代码', sortManager: '管理公司',
        eyebrow: '越南开放式基金', title: '投资基金',
        description: '跟踪越南开放式基金公布的净值与业绩。',
        search: '搜索基金代码、名称或管理公司…', allTypes: '全部基金类型',
        manager: '基金管理公司', allManagers: '全部管理公司',
        funds: '列表中的基金', types: '基金类型', refreshed: '数据获取时间',
        name: '基金 / 类型', issuer: '管理公司', type: '基金类型', nav: '最新净值（越南盾/份）', navAsOf: '净值日期',
        date: '净值日期', change: '上期净值', month: '1 个月', year: '近 1 年收益率',
        annualized: '年均收益率（3 年）', refresh: '刷新', loading: '正在加载基金…',
        error: '暂无基金价格，请重试。', empty: '没有匹配的基金。',
        stale: '来源暂时无法更新，当前显示最近保存的列表。',
        result: '只匹配基金', equity: '股票型', bond: '债券型', balanced: '平衡型', moneyMarket: '货币市场型',
        source: '来源：Fmarket · 净值按各基金的公布时间表更新。',
    },
};
