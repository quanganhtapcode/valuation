import { API, fetchAPI } from './core';

export interface MarketTakeawayNews {
    title?: string;
    url: string;
    source?: string;
    publish_date?: string;
    symbol?: string;
}

export interface MarketTakeawayMover {
    symbol: string;
    company_name: string;
    price: number;
    change_pct: number;
    value: number;
    exchange: string;
    direction: 'up' | 'down';
    news: MarketTakeawayNews[];
}

export interface MarketTakeawayWatchItem {
    symbol: string;
    takeaway: string;
    takeaway_vi?: string;
    direction: 'up' | 'down' | 'neutral';
}

export interface MarketTakeawaysData {
    available: boolean;
    stale?: boolean;
    news_stale?: boolean;
    news_generated_at?: string;
    market_session_date?: string;
    market_data_available?: boolean;
    news_sources?: Array<{
        title: string;
        symbol?: string;
        title_en?: string;
        title_vi?: string;
        url: string;
        source?: string;
        published_at: string;
        coverage?: number;
    }>;
    headline: string;
    headline_vi?: string;
    summary: string[];
    summary_vi?: string[];
    market_summary?: string[];
    market_summary_vi?: string[];
    news_summary?: string[];
    news_summary_vi?: string[];
    watchlist?: MarketTakeawayWatchItem[];
    movers: MarketTakeawayMover[];
    recent_news?: MarketTakeawayNews[];
    model: string;
    generated_at: string;
}

export interface AiAnalysisData {
    available: boolean;
    ticker?: string;
    quarter?: string;
    analysis_vi?: string;
    analysis_json?: string;
    news_json?: string;
    model?: string;
    generated_at?: string;
}

export async function fetchAiAnalysis(symbol: string): Promise<AiAnalysisData> {
    try {
        const result = await fetchAPI<AiAnalysisData & { analysis?: unknown; news?: unknown }>(
            `${API.STOCK_AI_ANALYSIS(symbol)}?compact=1`,
        );
        const asJson = (value: unknown) => value == null ? undefined
            : typeof value === 'string' ? value : JSON.stringify(value);
        const { analysis, news, ...data } = result;
        return {
            ...data,
            analysis_json: analysis === undefined ? data.analysis_json : asJson(analysis),
            news_json: news === undefined ? data.news_json : asJson(news),
        };
    } catch {
        return { available: false };
    }
}

export async function fetchMarketTakeaways(): Promise<MarketTakeawaysData | null> {
    try {
        // A brief edge snapshot avoids a cross-region round trip on every visit.
        return await fetchAPI<MarketTakeawaysData>(`${API.AI_TAKEAWAYS}?compact=1`);
    } catch {
        return null;
    }
}
