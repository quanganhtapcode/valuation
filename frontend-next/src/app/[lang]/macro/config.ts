export interface RateItem {
    symbol: string;
    name: string;
    price: number;
    change: number;
    changePercent: number;
    unit?: string;
    updatedAt?: string;
}

export interface PricePoint {
    date: string;
    close: number;
}

export interface RatesData {
    exchange_rates: RateItem[];
    commodities: RateItem[];
}

export type VietnamSubTabId = 'growth' | 'prices' | 'trade' | 'money' | 'labour';
export const RATES_REFRESH_MS = 5 * 60 * 1000;

export function fmtVndPrice(val: number) {
    if (val >= 1000) return val.toLocaleString('en-US', { maximumFractionDigits: 0 });
    if (val >= 10) return val.toFixed(2);
    return val.toFixed(4);
}

export function fmtUsdPrice(val: number) {
    if (val >= 1000) return val.toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
    return val.toFixed(2);
}

export function fmtVndChange(val: number) {
    const abs = Math.abs(val);
    return `${val >= 0 ? '+' : '-'}${abs >= 10 ? abs.toFixed(0) : abs.toFixed(2)}`;
}

export function fmtUsdChange(val: number) {
    return `${val >= 0 ? '+' : '-'}${Math.abs(val).toFixed(2)}`;
}

const fmtPct = (v: number) => `${v.toFixed(2)}%`;
const fmtBillUSD = (v: number) => `${(v / 1e9).toFixed(1)} tỷ $`;
const fmtTrVND = (v: number) => `${(v / 1e12).toLocaleString('en-US', { maximumFractionDigits: 0 })} nghìn tỷ ₫`;
const fmtMilVND = (v: number) => `${(v / 1e6).toFixed(1)} triệu ₫`;
const fmtMilPpl = (v: number) => `${(v / 1e6).toFixed(1)}M người`;
const fmtUSD = (v: number) => `$${v.toLocaleString('en-US', { maximumFractionDigits: 0 })}`;
const fmtUSDL = (v: number) => `$${v.toFixed(2)}/L`;
const fmtIdx = (v: number) => v.toFixed(2);

export interface FFCardDef {
    channel: string;
    label: string;
    fmt: (p: number) => string;
}

export const FF_FOREX_CHANNELS = [
    { channel: 'EUR/USD', label: 'EUR/USD', fmt: (p: number) => p.toFixed(4) },
    { channel: 'GBP/USD', label: 'GBP/USD', fmt: (p: number) => p.toFixed(4) },
    { channel: 'USD/JPY', label: 'USD/JPY', fmt: (p: number) => p.toFixed(2) },
    { channel: 'AUD/USD', label: 'AUD/USD', fmt: (p: number) => p.toFixed(4) },
    { channel: 'USD/CHF', label: 'USD/CHF', fmt: (p: number) => p.toFixed(4) },
    { channel: 'USD/CAD', label: 'USD/CAD', fmt: (p: number) => p.toFixed(4) },
    { channel: 'NZD/USD', label: 'NZD/USD', fmt: (p: number) => p.toFixed(4) },
] as const;

export const FF_ASIA_CHANNELS = [
    { channel: 'Nikkei225/USD', label: 'Nikkei 225', fmt: (p: number) => p.toLocaleString('en', { maximumFractionDigits: 0 }) },
    { channel: 'KOSPI/USD', label: 'KOSPI', fmt: (p: number) => p.toLocaleString('en', { maximumFractionDigits: 2 }) },
    { channel: 'ASX/USD', label: 'ASX 200', fmt: (p: number) => p.toLocaleString('en', { maximumFractionDigits: 0 }) },
] as const;

export const FF_EUROPE_CHANNELS = [
    { channel: 'DAX/USD', label: 'DAX', fmt: (p: number) => p.toLocaleString('en', { maximumFractionDigits: 0 }) },
    { channel: 'FTSE100/USD', label: 'FTSE 100', fmt: (p: number) => p.toLocaleString('en', { maximumFractionDigits: 0 }) },
    { channel: 'CAC/USD', label: 'CAC 40', fmt: (p: number) => p.toLocaleString('en', { maximumFractionDigits: 0 }) },
    { channel: 'STOXX50/USD', label: 'Euro Stoxx 50', fmt: (p: number) => p.toLocaleString('en', { maximumFractionDigits: 0 }) },
] as const;

export const FF_AMERICAS_CHANNELS = [
    { channel: 'SPX/USD', label: 'S&P 500', fmt: (p: number) => p.toLocaleString('en', { maximumFractionDigits: 0 }) },
    { channel: 'NDX/USD', label: 'Nasdaq 100', fmt: (p: number) => p.toLocaleString('en', { maximumFractionDigits: 0 }) },
    { channel: 'Dow/USD', label: 'Dow Jones', fmt: (p: number) => p.toLocaleString('en', { maximumFractionDigits: 0 }) },
    { channel: 'US2000/USD', label: 'Russell 2000', fmt: (p: number) => p.toLocaleString('en', { maximumFractionDigits: 0 }) },
    { channel: 'VIX/USD', label: 'VIX', fmt: (p: number) => p.toFixed(2) },
    { channel: 'DXY/USD', label: 'USD Index', fmt: (p: number) => p.toFixed(2) },
] as const;

export const FF_ALL_INDEX_CHANNELS = [...FF_ASIA_CHANNELS, ...FF_EUROPE_CHANNELS, ...FF_AMERICAS_CHANNELS];

interface TVConfig {
    titleVN: string;
    source: string;
    fmt: (v: number) => string;
    unitLabel: string;
    defaultDays: number;
    color: string;
    barChart?: boolean;
    freq: 'daily' | 'monthly' | 'annual';
    compareLag?: number;
    compareLabel?: string;
}

export const TV_CONFIGS: Record<string, TVConfig> = {
    'ECONOMICS:VNINBR': { titleVN: 'Lãi Suất Liên Ngân Hàng Qua Đêm', source: 'TradingView / NHNN · %/năm', fmt: fmtPct, unitLabel: '%/năm', defaultDays: 365, color: 'indigo', freq: 'daily', compareLag: 1, compareLabel: 'kỳ trước' },
    'ECONOMICS:VNINTR': { titleVN: 'Lãi Suất Chính Sách', source: 'TradingView / NHNN · %/năm', fmt: fmtPct, unitLabel: '%/năm', defaultDays: 1825, color: 'blue', barChart: true, freq: 'monthly', compareLag: 12, compareLabel: 'cùng kỳ' },
    'ECONOMICS:VNDIR': { titleVN: 'Lãi Suất Tiền Gửi', source: 'TradingView / WB · %/năm', fmt: fmtPct, unitLabel: '%/năm', defaultDays: 3650, color: 'violet', freq: 'annual', compareLag: 1, compareLabel: 'năm trước' },
    'ECONOMICS:VNGDPYY': { titleVN: 'Tăng Trưởng GDP (YoY)', source: 'TradingView / GSO · %/năm', fmt: fmtPct, unitLabel: '%/năm', defaultDays: 1825, color: 'emerald', barChart: true, freq: 'monthly', compareLag: 4, compareLabel: 'cùng kỳ' },
    'ECONOMICS:VNGDPCP': { titleVN: 'GDP Thực Tế (hàng quý)', source: 'TradingView / GSO · nghìn tỷ ₫', fmt: fmtTrVND, unitLabel: 'nghìn tỷ ₫', defaultDays: 1825, color: 'blue', freq: 'monthly', compareLag: 4, compareLabel: 'cùng kỳ' },
    'ECONOMICS:VNGDPS': { titleVN: 'GDP - Dịch Vụ', source: 'TradingView / GSO · nghìn tỷ ₫', fmt: fmtTrVND, unitLabel: 'nghìn tỷ ₫', defaultDays: 1825, color: 'cyan', freq: 'monthly', compareLag: 4, compareLabel: 'cùng kỳ' },
    'ECONOMICS:VNGDPMAN': { titleVN: 'GDP - Công Nghiệp', source: 'TradingView / GSO · nghìn tỷ ₫', fmt: fmtTrVND, unitLabel: 'nghìn tỷ ₫', defaultDays: 1825, color: 'orange', freq: 'monthly', compareLag: 4, compareLabel: 'cùng kỳ' },
    'ECONOMICS:VNGDPA': { titleVN: 'GDP - Nông Nghiệp', source: 'TradingView / GSO · nghìn tỷ ₫', fmt: fmtTrVND, unitLabel: 'nghìn tỷ ₫', defaultDays: 1825, color: 'lime', freq: 'monthly', compareLag: 4, compareLabel: 'cùng kỳ' },
    'ECONOMICS:VNGDPPC': { titleVN: 'GDP Bình Quân Đầu Người', source: 'TradingView / WB · USD', fmt: fmtUSD, unitLabel: 'USD', defaultDays: 3650, color: 'violet', freq: 'annual', compareLag: 1, compareLabel: 'năm trước' },
    'ECONOMICS:VNGNP': { titleVN: 'GNP', source: 'TradingView / WB · nghìn tỷ ₫', fmt: fmtTrVND, unitLabel: 'nghìn tỷ ₫', defaultDays: 3650, color: 'teal', freq: 'annual', compareLag: 1, compareLabel: 'năm trước' },
    'ECONOMICS:VNGFCF': { titleVN: 'Đầu Tư Tài Sản Cố Định', source: 'TradingView / WB · nghìn tỷ ₫', fmt: fmtTrVND, unitLabel: 'nghìn tỷ ₫', defaultDays: 3650, color: 'amber', barChart: true, freq: 'annual', compareLag: 1, compareLabel: 'năm trước' },
    'ECONOMICS:VNIRYY': { titleVN: 'Lạm Phát (YoY)', source: 'TradingView / GSO · %/năm', fmt: fmtPct, unitLabel: '%/năm', defaultDays: 1825, color: 'rose', freq: 'monthly', compareLag: 12, compareLabel: 'cùng kỳ' },
    'ECONOMICS:VNCPI': { titleVN: 'Chỉ Số Giá Tiêu Dùng (CPI)', source: 'TradingView / GSO · chỉ số', fmt: fmtIdx, unitLabel: 'chỉ số', defaultDays: 1825, color: 'orange', freq: 'monthly', compareLag: 12, compareLabel: 'cùng kỳ' },
    'ECONOMICS:VNFI': { titleVN: 'Lạm Phát Thực Phẩm', source: 'TradingView / GSO · %/năm', fmt: fmtPct, unitLabel: '%/năm', defaultDays: 1825, color: 'amber', freq: 'monthly', compareLag: 12, compareLabel: 'cùng kỳ' },
    'ECONOMICS:VNCIR': { titleVN: 'Lạm Phát Lõi', source: 'TradingView / GSO · %/năm', fmt: fmtPct, unitLabel: '%/năm', defaultDays: 1825, color: 'red', freq: 'monthly', compareLag: 12, compareLabel: 'cùng kỳ' },
    'ECONOMICS:VNGASP': { titleVN: 'Giá Xăng Dầu', source: 'TradingView / VN · USD/lít', fmt: fmtUSDL, unitLabel: 'USD/lít', defaultDays: 1095, color: 'yellow', freq: 'monthly', compareLag: 12, compareLabel: 'cùng kỳ' },
    'ECONOMICS:VNFER': { titleVN: 'Dự Trữ Ngoại Hối', source: 'TradingView / NHNN · tỷ $', fmt: fmtBillUSD, unitLabel: 'tỷ $', defaultDays: 1825, color: 'emerald', freq: 'monthly', compareLag: 12, compareLabel: 'cùng kỳ' },
    'ECONOMICS:VNM2': { titleVN: 'Cung Tiền M2', source: 'TradingView / WB · nghìn tỷ ₫', fmt: fmtTrVND, unitLabel: 'nghìn tỷ ₫', defaultDays: 3650, color: 'violet', freq: 'annual', compareLag: 1, compareLabel: 'năm trước' },
    'ECONOMICS:VNEXP': { titleVN: 'Xuất Khẩu', source: 'TradingView / Hải quan VN · tỷ $', fmt: fmtBillUSD, unitLabel: 'tỷ $', defaultDays: 1095, color: 'emerald', barChart: true, freq: 'monthly', compareLag: 12, compareLabel: 'cùng kỳ' },
    'ECONOMICS:VNIMP': { titleVN: 'Nhập Khẩu', source: 'TradingView / Hải quan VN · tỷ $', fmt: fmtBillUSD, unitLabel: 'tỷ $', defaultDays: 1095, color: 'rose', barChart: true, freq: 'monthly', compareLag: 12, compareLabel: 'cùng kỳ' },
    'ECONOMICS:VNBOT': { titleVN: 'Cán Cân Thương Mại', source: 'TradingView / Hải quan VN · tỷ $', fmt: fmtBillUSD, unitLabel: 'tỷ $', defaultDays: 1095, color: 'blue', barChart: true, freq: 'monthly', compareLag: 12, compareLabel: 'cùng kỳ' },
    'ECONOMICS:VNFDI': { titleVN: 'Đầu Tư Trực Tiếp Nước Ngoài (FDI)', source: 'TradingView / MPI · tỷ $', fmt: fmtBillUSD, unitLabel: 'tỷ $', defaultDays: 1095, color: 'indigo', barChart: true, freq: 'monthly', compareLag: 12, compareLabel: 'cùng kỳ' },
    'ECONOMICS:VNUR': { titleVN: 'Tỷ Lệ Thất Nghiệp', source: 'TradingView / GSO · %', fmt: fmtPct, unitLabel: '%', defaultDays: 1825, color: 'orange', freq: 'monthly', compareLag: 12, compareLabel: 'cùng kỳ' },
    'ECONOMICS:VNWAG': { titleVN: 'Lương Bình Quân', source: 'TradingView / GSO · triệu ₫/tháng', fmt: fmtMilVND, unitLabel: 'triệu ₫/tháng', defaultDays: 1825, color: 'cyan', freq: 'monthly', compareLag: 12, compareLabel: 'cùng kỳ' },
    'ECONOMICS:VNMW': { titleVN: 'Lương Tối Thiểu', source: 'TradingView / MoLISA · triệu ₫/tháng', fmt: fmtMilVND, unitLabel: 'triệu ₫/tháng', defaultDays: 3650, color: 'teal', freq: 'annual', compareLag: 1, compareLabel: 'năm trước' },
    'ECONOMICS:VNPOP': { titleVN: 'Dân Số', source: 'TradingView / WB · triệu người', fmt: fmtMilPpl, unitLabel: 'triệu người', defaultDays: 3650, color: 'slate', freq: 'annual', compareLag: 1, compareLabel: 'năm trước' },
    'ECONOMICS:VNIPYY': { titleVN: 'Sản Lượng Công Nghiệp (YoY)', source: 'TradingView / GSO · %/năm', fmt: fmtPct, unitLabel: '%/năm', defaultDays: 1095, color: 'orange', barChart: true, freq: 'monthly', compareLag: 12, compareLabel: 'cùng kỳ' },
    'ECONOMICS:VNRSYY': { titleVN: 'Doanh Thu Bán Lẻ (YoY)', source: 'TradingView / GSO · %/năm', fmt: fmtPct, unitLabel: '%/năm', defaultDays: 1095, color: 'cyan', barChart: true, freq: 'monthly', compareLag: 12, compareLabel: 'cùng kỳ' },
};

export const VIETNAM_SUBTABS: { id: VietnamSubTabId; label: string; subtitle: string }[] = [
    { id: 'growth', label: 'Tăng trưởng', subtitle: 'GDP, cơ cấu ngành, đầu tư tài sản' },
    { id: 'prices', label: 'Giá cả', subtitle: 'CPI, lạm phát, giá năng lượng' },
    { id: 'trade', label: 'Thương mại', subtitle: 'Xuất nhập khẩu, cán cân, FDI' },
    { id: 'money', label: 'Tiền tệ', subtitle: 'Lãi suất, M2, dự trữ ngoại hối' },
    { id: 'labour', label: 'Lao động', subtitle: 'Việc làm, thu nhập, dân số' },
];

export const VIETNAM_TAB_TV: Record<VietnamSubTabId, string[]> = {
    growth: ['ECONOMICS:VNGDPYY', 'ECONOMICS:VNGDPPC', 'ECONOMICS:VNGNP', 'ECONOMICS:VNGFCF'],
    prices: ['ECONOMICS:VNIRYY', 'ECONOMICS:VNCPI', 'ECONOMICS:VNCIR', 'ECONOMICS:VNFI', 'ECONOMICS:VNGASP'],
    trade: ['ECONOMICS:VNBOT', 'ECONOMICS:VNEXP', 'ECONOMICS:VNIMP', 'ECONOMICS:VNFDI'],
    money: ['ECONOMICS:VNINBR', 'ECONOMICS:VNINTR', 'ECONOMICS:VNFER', 'ECONOMICS:VNM2', 'ECONOMICS:VNDIR'],
    labour: ['ECONOMICS:VNUR', 'ECONOMICS:VNWAG', 'ECONOMICS:VNMW', 'ECONOMICS:VNPOP', 'ECONOMICS:VNIPYY', 'ECONOMICS:VNRSYY'],
};
