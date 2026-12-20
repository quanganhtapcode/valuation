/**
 * Public API compatibility exports.
 * Implement feature-specific requests in the corresponding *Api module.
 */

// Re-export types and stock-specific API functions
export * from '../types';

export * from './stock';

export { API, API_BASE, REALTIME_API_BASE, apiUrl, fetchAPI } from './core';

export { INDEX_MAP } from '../market/types';

export type { IndicesStreamStatus, MarketIndexData, VciIndexItem } from '../market/types';

export {
    fetchAllIndices,
    getPricesWsUrl,
    getWsUrl,
    isTradingHours,
    subscribeIndicesStream,
    subscribePricesStream,
} from '../market/realtime';

// Browser refresh cadence for price snapshots and idle polling.
export const PRICE_SYNC_INTERVAL_MS = 15000;

export const IDLE_REFRESH_INTERVAL_MS = 60000;

export { fetchPolymarketEvents } from './polymarket';

export type { PolymarketEvent } from './polymarket';

// Compatibility exports; new consumers can import their feature module directly.
export * from './news';
export * from './screener';
export * from './foreignFlow';
export * from './valuationChart';
export * from './overview';
export * from './gold';
export * from './lottery';
export * from './earnings';
export * from './aiInsights';
export * from '../format/date';
export * from '../format/number';
