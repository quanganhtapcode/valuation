import { apiFetch } from '@/lib/api/fetch';
/**
 * Stock API Functions
 * Functions to fetch stock data from SQLite-backed Python backend
 */

import { API, API_BASE, resolveApiLink } from './core';
import { requestStockQuote } from '../stock/quoteRequest';
import type { RealtimePrice, ValuationResult } from '../types';

/**
 * Unwrap API response — handles both flat responses and `{data: ...}` envelope.
 * Backend endpoints are inconsistent: some return data directly, others wrap it.
 */
function unwrap<T>(raw: unknown): T {
    if (raw && typeof raw === 'object' && 'data' in raw && raw.data !== undefined) {
        return (raw as { data: T }).data;
    }
    return raw as T;
}

/**
 * Get current/realtime price
 */
export async function fetchCurrentPrice(symbol: string): Promise<RealtimePrice | null> {
    try {
        const quote = await requestStockQuote(symbol);
        return quote ? unwrap<RealtimePrice>(quote) : null;
    } catch (error) {
        console.error(`Error fetching current price for ${encodeURIComponent(symbol.trim().toUpperCase())}:`, error);
        return null;
    }
}

/**
 * Calculate valuation with custom assumptions - POST
 */
export async function calculateValuation(symbol: string, assumptions: Record<string, unknown>, signal?: AbortSignal): Promise<ValuationResult | null> {
    const response = await apiFetch(API.VALUATION(symbol), {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(assumptions), signal,
    });
    const data = await response.json();
    if (!response.ok) throw new Error(typeof data?.error === 'string' ? data.error : `Valuation request failed (${response.status})`);
    return data;
}

// ==================== EXPORT EXCEL ====================

/**
 * Get Excel export URL for a symbol
 */
export async function getExcelExportUrl(symbol: string): Promise<string | null> {
    try {
        const response = await apiFetch(`${API_BASE}/stocks/${encodeURIComponent(symbol.trim().toUpperCase())}/workbook`);
        if (!response.ok) return null;
        const data = await response.json();
        return data.success && typeof data.url === 'string' ? resolveApiLink(data.url) : null;
    } catch (error) {
        console.error(`Error getting Excel URL for ${encodeURIComponent(symbol.trim().toUpperCase())}:`, error);
        return null;
    }
}
