import { API } from '@/lib/api/core';
import { fetchAiAnalysis } from '@/lib/api/aiInsights';
import { apiFetch } from '@/lib/api/fetch';
import { decodePriceHistory } from '@/lib/stock/priceHistory';
import type { ValuationResult } from '@/lib/types';
import { num, type Row } from './model';
import { loadResearch, type Research } from './research';

/** What the PDF adds to the valuation: forecasts, news, prices and signals. Any part can be missing. */

export interface ForecastYear {
    year: number; forecast: boolean; eps: number; bvps?: number; revenueGrowth: number | null; profitGrowth: number | null;
    roe: number | null; dividendYield: number | null;
}
export interface NewsItem { date: string; title: string; source: string; url: string }
export interface Quarter {
    period: string; revenue: number | null; revenueChange: number | null; profit: number | null; profitChange: number | null; operatingCash: number | null;
}
export interface Extras {
    forecasts: ForecastYear[];
    news: NewsItem[];
    summary: string;
    catalysts: string[];
    concerns: string[];
    watch: string;
    quarter: Quarter | null;
    prices: { date: string; close: number }[];
    research: Research | null;
    technical: { rsi: number | null; average200: number | null; support: number | null; resistance: number | null; buy: number; sell: number; date: string } | null;
}

const obj = (value: unknown) => (value && typeof value === 'object' ? value : {}) as Row;
const list = (value: unknown) => (Array.isArray(value) ? value as Row[] : []);
const text = (value: unknown) => (typeof value === 'string' ? value.trim() : '');
const maybe = (value: unknown, scale = 1) => (value == null || !Number.isFinite(Number(value)) ? null : Number(value) * scale);

function parse(json: string | undefined): Row {
    try { return obj(JSON.parse(json ?? '{}')); } catch { return {}; }
}

async function loadPrices(symbol: string): Promise<Extras['prices']> {
    const response = await apiFetch(`${API.PRICE_HISTORY(symbol)}?period=1Y`, { cache: 'no-store' });
    if (!response.ok) return [];
    const rows = decodePriceHistory(await response.json())?.data ?? [];
    return rows.map(row => ({ date: String(row.date ?? row.time ?? '').slice(0, 10), close: num(row.close) })).filter(row => row.date && row.close > 0);
}

async function loadTechnical(symbol: string): Promise<Extras['technical']> {
    const response = await apiFetch(API.STOCK_TECHNICAL(symbol), { cache: 'no-store' });
    if (!response.ok) return null;
    const payload = obj(await response.json());
    return readTechnical(obj(payload.data ?? payload));
}

export function readTechnical(data: Row): Extras['technical'] {
    const find = (rows: unknown, name: string) => maybe(list(rows).find(row => row.name === name)?.value);
    const votes = obj(obj(data.gaugeSummary).values);
    const pivot = obj(data.pivot);
    if (!Object.keys(votes).length) return null;
    return {
        rsi: find(data.oscillators, 'rsi'), average200: find(data.movingAverages, 'sma200'),
        support: maybe(pivot.support1), resistance: maybe(pivot.resistance1),
        buy: num(votes.BUY), sell: num(votes.SELL), date: text(data.sessionDate),
    };
}

/** Joins the valuation response, the stored news analysis, prices and signals. */
export function readExtras(result: ValuationResult, analysis: Row, prices: Extras['prices'], technical: Extras['technical'], research: Research | null = null): Extras {
    const years = list(obj(obj(result.inputs).analyst_forecast).years);
    const financials = obj(analysis.financials);
    const strip = (title: string) => title.replace(new RegExp(`^${result.symbol}:\\s*`), '');
    // Exclude third-party commentary as a whole. Never remove attribution from a quoted claim.
    const editorial = (value: string) => result.symbol !== 'VCI' && /viet\s*cap\b|\bVCSC\b/i.test(value) ? '' : value;
    const points = (value: unknown) => list(value).map(entry => text(typeof entry === 'string' ? entry : entry.point)).map(editorial).filter(Boolean);
    const seen = new Set<string>();
    const news = [
        ...list(obj(result.news_overlay).items).map(item => ({ date: text(item.publish_date).slice(0, 10), title: strip(text(item.title)), source: text(item.source), url: text(item.url) })),
        ...list(analysis.sources).map(item => ({ date: text(item.date).slice(0, 10), title: strip(text(item.title)), source: text(item.source), url: text(item.url) })),
    ].filter(item => editorial(item.title) && (!item.source || editorial(item.source)) && !seen.has(item.title) && seen.add(item.title)).sort((a, b) => b.date.localeCompare(a.date));
    return {
        forecasts: years.filter(row => num(row.eps) !== 0).map(row => ({
            year: num(row.year), forecast: row.is_forecast === true, eps: num(row.eps), bvps: num(row.bvps),
            revenueGrowth: maybe(row.revenue_growth, 0.01), profitGrowth: maybe(row.profit_growth, 0.01),
            roe: maybe(row.roe, 0.01), dividendYield: maybe(row.dividend_yield, 0.01),
        })).sort((a, b) => a.year - b.year).slice(-5),
        news,
        summary: editorial(text(analysis.summary)), catalysts: points(analysis.bull_case), concerns: points(analysis.bear_case), watch: editorial(text(analysis.watch_out)),
        quarter: financials.period ? {
            period: text(financials.period).replace('.', '/'), revenue: maybe(financials.revenue), revenueChange: maybe(financials.revenue_yoy, 0.01),
            profit: maybe(financials.profit), profitChange: maybe(financials.profit_yoy, 0.01), operatingCash: maybe(financials.operating_cash),
        } : null,
        prices, technical, research,
    };
}

export async function loadExtras(symbol: string, result: ValuationResult): Promise<Extras> {
    const [analysis, prices, technical, research] = await Promise.all([
        fetchAiAnalysis(symbol).then(data => parse(data.news_json)),
        loadPrices(symbol).catch(() => []),
        loadTechnical(symbol).catch(() => null),
        loadResearch(symbol).catch(() => null),
    ]);
    const from = new Date();
    from.setFullYear(from.getFullYear() - 1);
    const start = from.toISOString().slice(0, 10);
    return readExtras(result, analysis, prices.filter(row => row.date >= start), technical, research);
}
