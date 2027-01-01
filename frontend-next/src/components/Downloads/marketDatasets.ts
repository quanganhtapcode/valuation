import type { Lang } from '@/lib/i18n/translations';
import { dataLang } from '@/lib/i18n/localePath';

type Text = Record<Lang, string>;
type Example = Record<string, string | number | null>;

/** One entry of /exports/catalog. */
export type Dataset = {
    id: string;
    name: { vi: string; en: string };
    note: { vi: string; en: string };
    available: boolean;
    dated: boolean;
    symbols: boolean;
    require_symbols: boolean;
    source: string;
    standard_columns: string[];
    labels: Record<string, { vi: string; en: string }>;
    examples: { standard?: Example };
    first_date: string | null;
    last_date: string | null;
    rows: number | null;
    rows_last_year: number | null;
    options: { symbol: string; name: { vi: string; en: string }; group?: string }[];
};

const GROUPS: { name: Text; ids: string[] }[] = [
    { name: { vi: 'Giá', en: 'Prices', cn: '价格' }, ids: ['adjusted-prices', 'stock-prices', 'index-prices'] },
    { name: { vi: 'Định giá', en: 'Valuation', cn: '估值' }, ids: ['daily-ratios', 'index-valuations', 'screener'] },
    { name: { vi: 'Doanh nghiệp', en: 'Companies', cn: '公司' }, ids: ['companies', 'hose-boards', 'news-events'] },
    { name: { vi: 'Khác', en: 'Other', cn: '其他' }, ids: ['foreign-flow', 'market-breadth', 'fund-nav', 'macro-prices'] },
];

const SYMBOL_GROUPS: Record<string, Text> = {
    growth: { vi: 'GDP, chỉ tiêu chung', en: 'GDP, main figures', cn: 'GDP 总体指标' },
    'gdp-growth': { vi: 'GDP theo ngành: tăng trưởng từng quý', en: 'GDP by sector: quarterly growth', cn: '分行业 GDP：季度增速' },
    'gdp-ytd': { vi: 'GDP theo ngành: tăng trưởng lũy kế', en: 'GDP by sector: year-to-date growth', cn: '分行业 GDP：累计增速' },
    'gdp-value': { vi: 'GDP theo ngành: giá trị', en: 'GDP by sector: value', cn: '分行业 GDP：金额' },
    activity: { vi: 'Sản xuất, bán lẻ, đầu tư', en: 'Output, retail, investment', cn: '生产、零售、投资' },
    iip: { vi: 'Sản xuất công nghiệp theo ngành: từng tháng', en: 'Industrial output by industry: monthly', cn: '分行业工业生产：当月' },
    'iip-ytd': { vi: 'Sản xuất công nghiệp theo ngành: lũy kế', en: 'Industrial output by industry: year to date', cn: '分行业工业生产：累计' },
    invest: { vi: 'Vốn đầu tư theo nguồn, FDI', en: 'Investment by source, FDI', cn: '按来源投资、FDI' },
    tourists: { vi: 'Khách quốc tế theo nước', en: 'Foreign visitors by country', cn: '按国家入境游客' },
    transport: { vi: 'Vận tải hành khách, hàng hóa', en: 'Passenger and freight transport', cn: '客运与货运' },
    prices: { vi: 'CPI, xăng, vàng, nông sản', en: 'CPI, fuel, gold, farm prices', cn: 'CPI、燃油、黄金、农产品' },
    cpi: { vi: 'CPI theo nhóm hàng, quyền số', en: 'CPI by item, with weights', cn: '分项 CPI 与权重' },
    rates: { vi: 'Lãi suất, trái phiếu', en: 'Interest rates, bonds', cn: '利率与债券' },
    money: { vi: 'Tiền tệ, tín dụng, OMO', en: 'Money, credit, OMO', cn: '货币、信贷、公开市场' },
    trade: { vi: 'Thương mại, FDI, BOP', en: 'Trade, FDI, BOP', cn: '贸易、FDI、国际收支' },
    exports: { vi: 'Xuất khẩu theo mặt hàng', en: 'Exports by product', cn: '按商品出口' },
    imports: { vi: 'Nhập khẩu: nông sản, nhiên liệu, hóa chất', en: 'Imports: farm products, fuel, chemicals', cn: '进口：农产品、燃料、化工' },
    'imports-industry': { vi: 'Nhập khẩu: vật liệu, máy móc, xe, điện tử', en: 'Imports: materials, machinery, vehicles, electronics', cn: '进口：材料、机械、车辆、电子' },
    partners: { vi: 'Xuất nhập khẩu theo nước', en: 'Trade by partner country', cn: '按国家进出口' },
    fiscal: { vi: 'Ngân sách, nợ, thuế', en: 'Budget, debt, taxes', cn: '财政、债务、税收' },
    jobs: { vi: 'Dân số, lao động', en: 'Population and jobs', cn: '人口与就业' },
    fx: { vi: 'Tỷ giá USD/VND', en: 'USD/VND rates', cn: '美元兑越南盾' },
    'fx-cross': { vi: 'Tỷ giá ngoại tệ khác ra VND', en: 'Other currencies to VND', cn: '其他货币兑越南盾' },
    'fx-world': { vi: 'USD với các đồng tiền lớn', en: 'USD against major currencies', cn: '美元兑主要货币' },
    'fx-asia': { vi: 'USD với tiền châu Á', en: 'USD against Asian currencies', cn: '美元兑亚洲货币' },
    'fx-other': { vi: 'USD với tiền các nước khác', en: 'USD against other currencies', cn: '美元兑其他货币' },
    commodities: { vi: 'Năng lượng, kim loại', en: 'Energy and metals', cn: '能源与金属' },
    farm: { vi: 'Nông sản thế giới', en: 'World farm products', cn: '全球农产品' },
    'commodities-month': { vi: 'Hàng hóa theo tháng từ 1960', en: 'Commodities, monthly since 1960', cn: '大宗商品（1960 年起每月）' },
    'us-china': { vi: 'Mỹ, Trung Quốc', en: 'US and China', cn: '美国与中国' },
    countries: { vi: 'Các nước khác', en: 'Other countries', cn: '其他国家' },
    stocks: { vi: 'Chứng khoán thế giới', en: 'World stock indexes', cn: '全球股指' },
};

// Where each part of the long list starts.
const SECTIONS: { name: Text; first: string }[] = [
    { name: { vi: 'Việt Nam', en: 'Vietnam', cn: '越南' }, first: 'growth' },
    { name: { vi: 'Tỷ giá', en: 'Exchange rates', cn: '汇率' }, first: 'fx' },
    { name: { vi: 'Thế giới', en: 'World', cn: '全球' }, first: 'commodities' },
];

/** Ready-made lists of symbols, for datasets too varied to pick from one by one. */
export const symbolGroups = (dataset: Dataset, lang: Lang) => Object.entries(SYMBOL_GROUPS)
    .map(([id, name]) => ({ id, name: name[lang], symbols: dataset.options.filter(item => item.group === id).map(item => item.symbol) }))
    .filter(group => group.symbols.length);

/** The same lists under the headings of the dropdown. */
export function symbolSections(groups: ReturnType<typeof symbolGroups>, lang: Lang) {
    const ids = Object.keys(SYMBOL_GROUPS);
    const starts = SECTIONS.map(section => ids.indexOf(section.first));
    return SECTIONS.map((section, index) => ({
        name: section.name[lang],
        groups: groups.filter(group => ids.indexOf(group.id) >= starts[index] && ids.indexOf(group.id) < (starts[index + 1] ?? ids.length)),
    })).filter(section => section.groups.length);
}

/** The datasets by group; one the page does not know yet joins the last group. */
export function datasetGroups(catalog: Dataset[], lang: Lang) {
    const known = GROUPS.flatMap(group => group.ids);
    const extra = catalog.filter(item => !known.includes(item.id));
    return GROUPS.map((group, index) => ({
        name: group.name[lang],
        items: [
            ...group.ids.flatMap(id => catalog.find(item => item.id === id) ?? []),
            ...(index === GROUPS.length - 1 ? extra : []),
        ],
    })).filter(group => group.items.length);
}

const SUMMARIES: Record<string, Text> = {
    'adjusted-prices': { vi: 'Giá mở, cao, thấp, đóng cửa và khối lượng theo ngày.', en: 'Daily open, high, low, close and volume.', cn: '每日开高低收和成交量。' },
    'stock-prices': { vi: 'Giá đúng như đã khớp trên sàn ngày hôm đó, chưa tính chia tách và cổ tức.', en: 'Prices as traded on the day, before splits and dividends.', cn: '当日实际成交价格，未计入拆股和分红。' },
    'index-prices': { vi: 'Điểm số và thanh khoản theo ngày của VN-Index, VN30, HNX và UPCoM.', en: 'Daily levels and turnover of VN-Index, VN30, HNX and UPCoM.', cn: 'VN-Index、VN30、HNX 和 UPCoM 的每日点位和成交。' },
    'daily-ratios': { vi: 'P/E và P/B của từng cổ phiếu qua từng ngày.', en: 'P/E and P/B of each stock, day by day.', cn: '每只股票每日的 P/E 和 P/B。' },
    'index-valuations': { vi: 'P/E, P/B và điểm số VN-Index theo ngày.', en: 'Daily P/E, P/B and level of VN-Index.', cn: 'VN-Index 每日的 P/E、P/B 和点位。' },
    screener: { vi: 'Giá, vốn hóa, P/E, ROE và tăng trưởng mới nhất của mọi cổ phiếu.', en: 'Latest price, market cap, P/E, ROE and growth of every stock.', cn: '所有股票的最新价格、市值、P/E、ROE 和增长。' },
    companies: { vi: 'Tên, sàn niêm yết và ngành ICB 4 cấp của từng doanh nghiệp.', en: 'Name, exchange and four-level ICB sector of each company.', cn: '每家公司的名称、交易所和四级 ICB 行业。' },
    'hose-boards': { vi: 'Cổ phiếu HOSE thuộc bảng PRIME hay STANDARD.', en: 'Whether each HOSE stock is on the PRIME or STANDARD board.', cn: '每只 HOSE 股票属于 PRIME 还是 STANDARD 板块。' },
    'news-events': { vi: 'Ngày và tiêu đề tin tức, cổ tức, sự kiện của từng mã.', en: 'Dates and headlines of news, dividends and events by stock.', cn: '每只股票的新闻、分红和事件的日期与标题。' },
    'foreign-flow': { vi: 'Khối ngoại mua bán toàn thị trường theo từng phút.', en: 'Foreign buying and selling across the market, minute by minute.', cn: '全市场外资买卖，按分钟统计。' },
    'market-breadth': { vi: 'Mỗi ngày có bao nhiêu mã nằm trên đường EMA50.', en: 'How many stocks are above their EMA50 each day.', cn: '每日有多少股票高于 EMA50。' },
    'fund-nav': { vi: 'Giá trị tài sản ròng theo ngày của các quỹ mở.', en: 'Daily net asset value of open-end funds.', cn: '开放式基金的每日净值。' },
    'macro-prices': { vi: 'GDP, CPI, lãi suất, tiền tệ, thương mại, tỷ giá, hàng hóa.', en: 'GDP, CPI, interest rates, money, trade, exchange rates, commodities.', cn: 'GDP、CPI、利率、货币、贸易、汇率、大宗商品。' },
};
// Short names for the buttons, where the group already gives the context.
const SHORT_NAMES: Record<string, Text> = {
    'adjusted-prices': { vi: 'Cổ phiếu (đã điều chỉnh)', en: 'Stocks (adjusted)', cn: '股票（复权）' },
    'stock-prices': { vi: 'Cổ phiếu (chưa điều chỉnh)', en: 'Stocks (unadjusted)', cn: '股票（未复权）' },
    'index-prices': { vi: 'Chỉ số', en: 'Indices', cn: '指数' },
    'daily-ratios': { vi: 'P/E, P/B cổ phiếu', en: 'Stock P/E, P/B', cn: '股票 P/E、P/B' },
    'index-valuations': { vi: 'P/E, P/B VN-Index', en: 'VN-Index P/E, P/B', cn: 'VN-Index P/E、P/B' },
    screener: { vi: 'Bộ lọc cổ phiếu', en: 'Stock screener', cn: '选股器' },
    companies: { vi: 'Danh mục và ngành', en: 'Directory and sectors', cn: '名录与行业' },
    'hose-boards': { vi: 'Bảng PRIME / STANDARD', en: 'PRIME / STANDARD boards', cn: 'PRIME / STANDARD 板块' },
    'news-events': { vi: 'Tin tức và sự kiện', en: 'News and events', cn: '新闻与事件' },
    'foreign-flow': { vi: 'Khối ngoại', en: 'Foreign flow', cn: '外资' },
    'market-breadth': { vi: 'Độ rộng EMA50', en: 'EMA50 breadth', cn: 'EMA50 广度' },
    'fund-nav': { vi: 'NAV quỹ mở', en: 'Fund NAV', cn: '基金净值' },
    'macro-prices': { vi: 'Vĩ mô, vàng, dầu, tỷ giá', en: 'Macro, gold, oil, FX', cn: '宏观、黄金、原油、汇率' },
};
export const datasetShortName = (item: Dataset, lang: Lang) => SHORT_NAMES[item.id]?.[lang] ?? datasetName(item, lang);

export const datasetSummary = (item: Dataset, lang: Lang) => SUMMARIES[item.id]?.[lang] ?? '';

// The API names datasets and columns in Vietnamese and English only.
const NAMES_CN: Record<string, string> = {
    'index-valuations': 'VNINDEX 估值与价格', 'index-prices': '市场指数历史', 'stock-prices': '股票价格（未复权）', 'adjusted-prices': '股票价格（复权）', 'daily-ratios': '股票每日 P/E、P/B',
    companies: '公司与行业名录', 'hose-boards': 'HOSE 板块分类（PRIME / STANDARD）', screener: '选股器最新快照', 'foreign-flow': '外资分钟级交易', 'macro-prices': '越南宏观与国际价格',
    'news-events': '公司新闻与事件', 'fund-nav': '基金净值历史', 'market-breadth': 'EMA50 以上市场广度',
};
export const datasetName = (item: Dataset, lang: Lang) => (lang === 'cn' && NAMES_CN[item.id]) || item.name[dataLang(lang)];

// Only these notes say something the summary does not.
const NOTES_CN: Record<string, string> = {
    'hose-boards': '所有在 HOSE 上市的股票；筛选 board = PRIME 即为主板（Prime Board）。',
    'adjusted-prices': '已按拆股和分红复权，与图表一致。每周六早上更新。每次新的复权都会改变历史价格，请重新下载完整序列，不要与旧文件拼接。',
    'macro-prices': '每个指标只有一个代码和一个单位，由多个来源合并而成；“来源”列说明每个数值的出处。月度、季度和年度数据记在期末日期。CPI、PPI 等价格指数有时会更换基期。分行业 GDP 和工业生产、分项 CPI、按国家游客以及运输数据截至 2024 年 9 月或 10 月。按国家划分的进出口缺少 2024 年 10 月至 2026 年中的数据。',
};
export const datasetNote = (item: Dataset, lang: Lang) => !NOTES_CN[item.id] ? '' : lang === 'cn' ? NOTES_CN[item.id] : item.note[lang];

const COLUMNS_CN: Record<string, string> = {
    symbol: '股票代码', date: '日期', source: '来源', pe: '市盈率（P/E）', pb: '市净率（P/B）',
    open_vnd: '开盘价', high_vnd: '最高价', low_vnd: '最低价', close_vnd: '收盘价', close: '收盘值',
    open_points: '开盘点位', high_points: '最高点位', low_points: '最低点位', close_points: '收盘点位',
    ema50_points: '50 日指数移动平均', change_points: '点位变动', change_pct: '当日涨跌幅',
    volume: '成交量', value_vnd: '成交额', quality_status: '数据质量状态',
    name: '公司越南语名称', name_en: '公司英文名称', exchange: '交易所', board: 'HOSE 上市板块',
    price_vnd: '市场价格', market_cap_vnd: '市值',
    pe_ttm: '过去 12 个月 P/E', pb_ttm: '过去 12 个月 P/B', roe_ttm_pct: '过去 12 个月 ROE',
    net_margin_pct: '净利率', gross_margin_pct: '毛利率', revenue_yoy_pct: '营收同比增长',
    npatmi_yoy_qm1_pct: '上一季度归母净利润同比增长', sector: '行业越南语名称', sector_en: '行业英文名称',
    minute: '交易分钟', buy_volume: '外资买入量', sell_volume: '外资卖出量', buy_value_vnd: '外资买入额', sell_value_vnd: '外资卖出额',
    event_type: '事件类型', published_date: '发布日期', title: '标题', nav: '基金净值',
    above_count: '高于 EMA50 的股票数', total_count: '股票总数', above_pct: '高于 EMA50 的股票占比',
    ...Object.fromEntries([1, 2, 3, 4].flatMap(level => [[`icb_code${level}`, `ICB ${level} 级行业代码`], [`icb_name${level}`, `ICB ${level} 级行业名称`]])),
};
export const columnLabel = (item: Dataset, column: string, lang: Lang) =>
    (lang === 'cn' && (item.id === 'macro-prices' && column === 'symbol' ? '代码' : COLUMNS_CN[column])) || item.labels[column]?.[dataLang(lang)] || column;
