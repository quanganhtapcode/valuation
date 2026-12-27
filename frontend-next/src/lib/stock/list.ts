import type { Lang } from '@/lib/i18n/translations';
import { sectorName } from '@/lib/stock/sectors';

export type ListedTicker = {
    symbol: string;
    name: string;
    en_name?: string;
    sector: string;
    en_sector?: string;
    exchange: string;
};

/** Company names exist in Vietnamese and English only. */
export const tickerName = (ticker: ListedTicker, lang: Lang) =>
    (lang !== 'vi' && ticker.en_name) || ticker.name || ticker.symbol;
export const tickerSector = (ticker: ListedTicker, lang: Lang) =>
    (lang === 'en' && ticker.en_sector) || sectorName(ticker.sector || '', lang);

/** The name without its legal form, for tight spaces: "Ngân hàng Thương mại Cổ phần Á Châu" becomes "Á Châu". */
export function shortName(ticker: ListedTicker, lang: Lang): string {
    const name = tickerName(ticker, lang).trim();
    const short = name
        .replace(/^(?:Ngân hàng (?:Thương mại Cổ phần|TMCP)|(?:Tổng )?Công ty (?:Cổ phần|TNHH)(?: Tập đoàn)?)\s+/i, '')
        .replace(/\s+[-–]\s+(?:CTCP|Công ty Cổ phần)$/i, '')
        .replace(/^Joint Stock Commercial Bank (?:for|of)\s+/i, '')
        .replace(/[\s,-]+(?:Commercial )?Joint Stock (?:Commercial )?(?:Company|Corporation|Bank)$/i, '')
        .trim();
    return short || name;
}

/** The next tickers of the same sector, wrapping round so every page gets linked. */
export function sectorPeers<T extends ListedTicker>(tickers: readonly T[], symbol: string, count = 12): T[] {
    const sector = tickers.find(ticker => ticker.symbol === symbol)?.sector;
    if (!sector) return [];
    const group = tickers.filter(ticker => ticker.sector === sector)
        .sort((a, b) => a.symbol.localeCompare(b.symbol));
    const start = group.findIndex(ticker => ticker.symbol === symbol) + 1;
    return [...group.slice(start), ...group.slice(0, start - 1)].slice(0, count);
}

/** Sectors by size, each with its tickers in alphabetical order. */
export function groupBySector<T extends ListedTicker>(tickers: readonly T[], lang: Lang, other: string) {
    const groups = new Map<string, T[]>();
    for (const ticker of tickers) {
        const sector = tickerSector(ticker, lang) || other;
        groups.set(sector, [...(groups.get(sector) || []), ticker]);
    }
    return [...groups].map(([sector, items]) => ({
        sector, items: items.sort((a, b) => a.symbol.localeCompare(b.symbol)),
    })).sort((a, b) => b.items.length - a.items.length || a.sector.localeCompare(b.sector));
}

const plain = (text: string) => text.normalize('NFD').replace(/[\u0300-\u036f]/g, '').replace(/đ/gi, 'd').toLowerCase();

/** Tickers matching a symbol or company name, ignoring accents; symbol matches come first. */
export function searchTickers<T extends ListedTicker>(tickers: readonly T[], query: string, lang: Lang): T[] {
    const words = plain(query).split(/\s+/).filter(Boolean);
    if (!words.length) return [];
    const text = words.join(' ');
    const rank = (ticker: T) => {
        const symbol = ticker.symbol.toLowerCase();
        if (symbol === text) return 0;
        if (symbol.startsWith(text)) return 1;
        const name = ` ${plain(`${ticker.name} ${ticker.en_name || ''}`)}`;
        if (!words.every(word => name.includes(` ${word}`))) return -1;
        return plain(shortName(ticker, lang)).startsWith(text) ? 2 : 3;
    };
    return tickers.map(ticker => ({ ticker, rank: rank(ticker) })).filter(match => match.rank >= 0)
        .sort((a, b) => a.rank - b.rank || a.ticker.symbol.localeCompare(b.ticker.symbol))
        .map(match => match.ticker);
}
