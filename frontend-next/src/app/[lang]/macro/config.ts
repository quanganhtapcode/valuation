export interface RateItem {
    symbol: string;
    name: string;
    price: number;
    change: number;
    changePercent: number;
    unit?: string;
    updatedAt?: string;
}

export interface RatesData {
    exchange_rates: RateItem[];
    commodities: RateItem[];
}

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
