import { apiFetch } from '@/lib/api/fetch';
import { apiUrl } from '@/lib/api/core';
import { dataLang } from '@/lib/i18n/localePath';
import type { Lang } from '@/lib/i18n/translations';
import { getTickerData } from '@/lib/stock/tickerCache';
import { num, type History, type Row } from './model';

const KEPT_YEARS = 5;

async function statement(symbol: string, type: 'income' | 'balance' | 'cashflow'): Promise<Row[]> {
    const response = await apiFetch(
        apiUrl(`/stocks/${symbol}/financials?type=${type}&period=year&limit=${KEPT_YEARS + 2}`), { cache: 'no-store' },
    );
    if (!response.ok) throw new Error(`Financial statements request failed (${response.status})`);
    const payload = await response.json();
    return Array.isArray(payload) ? payload : Array.isArray(payload?.data) ? payload.data : [];
}

/** The last five fiscal years of the three statements, oldest first. */
export async function loadHistory(symbol: string): Promise<History> {
    const [income, balance, cashflow] = await Promise.all([
        statement(symbol, 'income'), statement(symbol, 'balance'), statement(symbol, 'cashflow'),
    ]);
    const years = [...new Set([...income, ...balance, ...cashflow].map(row => num(row.year)).filter(year => year > 0))]
        .sort((a, b) => a - b).slice(-KEPT_YEARS);
    const pick = (rows: Row[]) => years.map(year => rows.find(row => num(row.year) === year) ?? {});
    return { income: pick(income), balance: pick(balance), cashflow: pick(cashflow), years };
}

/** Company name in the page's language; the ticker itself when the catalogue has none. */
export async function loadName(symbol: string, lang: Lang): Promise<string> {
    const tickers: { symbol?: string; name?: string; en_name?: string }[] = (await getTickerData())?.tickers ?? [];
    const found = tickers.find(ticker => ticker.symbol === symbol);
    return (dataLang(lang) === 'vi' ? found?.name : found?.en_name || found?.name) || symbol;
}
