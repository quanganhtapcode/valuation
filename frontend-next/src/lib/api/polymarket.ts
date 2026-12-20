import { API, fetchAPI } from './core';
import type { PolymarketEvent } from '../market/polymarketSelection';

export type { PolymarketEvent } from '../market/polymarketSelection';

export async function fetchPolymarketEvents(): Promise<PolymarketEvent[]> {
    return fetchAPI<PolymarketEvent[]>(`${API.POLYMARKET_EVENTS}?compact=1`);
}
