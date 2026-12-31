import { dataLang } from '@/lib/i18n/localePath';
import 'server-only';
import { apiFetch } from '@/lib/api/fetch';
import { BACKEND_API } from '@/lib/api/backend.server';
import { backendRequestHeaders } from '@/lib/api/headers';
import type { Lang } from '@/lib/i18n/translations';
import { profileToText } from './profileText';

export type StockSnapshot = {
    description: string;
    /** Epoch milliseconds when the figures were read; null without figures. */
    fetchedAt: number | null;
    price: number | null;
    marketCap: number | null;
    pe: number | null;
    pb: number | null;
    roe: number | null;
    roa: number | null;
    netMargin: number | null;
};

async function getJson(path: string): Promise<any> {
    try {
        const response = await apiFetch(`${BACKEND_API}/${path}`, {
            headers: backendRequestHeaders,
            next: { revalidate: 3600 },
            signal: AbortSignal.timeout(1500),
        });
        return response.ok ? await response.json() : null;
    } catch {
        return null;
    }
}

// The API reports missing figures as null or 0.
function figure(value: unknown): number | null {
    return typeof value === 'number' && Number.isFinite(value) && value !== 0 ? value : null;
}

/** Figures and profile for the cached HTML, so they are readable without JavaScript. */
export async function getStockSnapshot(symbol: string, lang: Lang): Promise<StockSnapshot> {
    const [summary, profile] = await Promise.all([
        getJson(`stocks/${symbol}/summary?realtime=0`),
        getJson(`companies/${symbol}/description?lang=${dataLang(lang)}`),
    ]);
    const data = summary?.data || summary || {};
    const price = figure(data.current_price);
    return {
        description: profile?.available && typeof profile.profile === 'string' ? profileToText(profile.profile) : '',
        fetchedAt: price === null ? null : Date.now(),
        price,
        marketCap: figure(data.market_cap),
        pe: figure(data.pe),
        pb: figure(data.pb),
        roe: figure(data.roe),
        roa: figure(data.roa),
        netMargin: figure(data.after_tax_margin ?? data.net_profit_margin),
    };
}
