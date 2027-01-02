import { apiFetch } from '@/lib/api/fetch';
import { apiUrl } from '@/lib/api/core';
let cachedTickers: any = null;
let pendingTickers: Promise<any> | null = null;

export async function getTickerData() {
    if (cachedTickers) return cachedTickers;
    if (pendingTickers) return pendingTickers;

    // Navbar, watchlist and search can request the same directory simultaneously.
    pendingTickers = (async () => {
        try {
            const response = await apiFetch(apiUrl('/tickers'));
            if (response.ok) {
                const data = await response.json();
                // Names, search and the watchlist treat ETFs like any other ticker.
                cachedTickers = { ...data, tickers: [...(data.tickers ?? []), ...(data.etfs ?? [])] };
                return cachedTickers;
            }
        } catch (e) {
            console.error('Error loading ticker cache:', e);
        }
        return null;
    })();
    try {
        return await pendingTickers;
    } finally {
        pendingTickers = null;
    }
}
