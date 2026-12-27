import { API } from '@/lib/api/core';
import { apiFetch } from '@/lib/api/fetch';
import { calculateValuation } from '@/lib/api/stock';
import type { ModelKey } from '../valuationModels';

/** Replay the last successful assumptions, with a fresh market price unless explicitly overridden. */
export async function refreshValuation(
    symbol: string, inputs: Record<string, unknown>, customWeights?: Partial<Record<ModelKey, number>>,
) {
    let price = inputs.currentPrice;
    if (price == null) {
        const response = await apiFetch(API.STOCK_QUOTE(symbol), { cache: 'no-store', signal: AbortSignal.timeout(10000) });
        if (!response.ok) throw new Error('Market quote unavailable');
        const quote = await response.json();
        if (quote.symbol !== symbol || quote.success === false) throw new Error('Invalid market quote');
        price = quote.current_price ?? quote.price;
    }
    if (typeof price !== 'number' || !Number.isFinite(price) || price <= 0) throw new Error('Missing report price');
    const result = await calculateValuation(symbol, {
        ...inputs, currentPrice: price, modelWeights: customWeights, useCustomWeights: !!customWeights,
    }, AbortSignal.timeout(30000));
    if (!result?.success || result.inputs?.current_price !== price) throw new Error('Could not refresh valuation');
    return result;
}
