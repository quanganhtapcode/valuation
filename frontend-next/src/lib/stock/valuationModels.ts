import type { ValuationResult } from '@/lib/types';

export const VALUATION_MODEL_KEYS = ['fcfe', 'fcff', 'justified_pe', 'justified_pb', 'graham'] as const;
export type ModelKey = typeof VALUATION_MODEL_KEYS[number];
type Selection = Record<ModelKey, { enabled: boolean; weight: number }>;

export function isModelAvailable(key: ModelKey, result?: ValuationResult | null, isBank = false): boolean {
    if ((isBank || result?.inputs?.is_bank) && (key === 'fcfe' || key === 'fcff')) return false;
    const diagnostic = result?.model_diagnostics?.[key];
    if (diagnostic && (!diagnostic.available || !diagnostic.applicable)) return false;
    if (!result?.valuations) return true;
    const value = Number(result.valuations[key]);
    return Number.isFinite(value) && value > 0;
}

export function reconcileModelSelection<T extends Selection>(
    selection: T, result: ValuationResult, preserveSelection = false,
): T {
    const policy = result.inputs?.model_weights as Partial<Record<ModelKey, number>> | undefined;
    const next = { ...selection };
    for (const key of VALUATION_MODEL_KEYS) {
        const enabled = isModelAvailable(key, result) && (preserveSelection ? selection[key].enabled : policy ? Number(policy[key]) > 0 : selection[key].enabled);
        const weight = enabled ? Number((preserveSelection ? selection[key].weight : policy?.[key]) ?? selection[key].weight) : 0;
        next[key] = { ...selection[key], enabled, weight: Number.isFinite(weight) && weight > 0 ? weight : 0 };
    }
    const total = VALUATION_MODEL_KEYS.reduce((sum, key) => sum + next[key].weight, 0);
    const enabled = VALUATION_MODEL_KEYS.filter(key => next[key].enabled);
    for (const key of VALUATION_MODEL_KEYS) {
        next[key] = { ...next[key], weight: !next[key].enabled ? 0 : total > 0 ? next[key].weight * 100 / total : 100 / enabled.length };
    }
    return next;
}

export function weightedValuation(
    values: Partial<Record<ModelKey, number>> | undefined, weights: Partial<Record<ModelKey, number>>,
    keepZeroValues = false,
): number {
    let sum = 0;
    let total = 0;
    for (const key of VALUATION_MODEL_KEYS) {
        const value = Number(values?.[key]);
        const weight = Number(weights[key]);
        if (Number.isFinite(value) && (value > 0 || (keepZeroValues && value === 0)) && Number.isFinite(weight) && weight > 0) {
            sum += value * weight;
            total += weight;
        }
    }
    return total > 0 ? sum / total : 0;
}

export type Verdict = 'strongBuy' | 'accumulate' | 'hold' | 'sell';
/** Smallest upside for each verdict; anything between ACCUMULATE and SELL is a hold. */
export const VERDICT_LIMITS = { strongBuy: 0.15, accumulate: 0.05, sell: -0.10 };

/** The page, the Excel model and the PDF all use this rule. Null without a price or a fair value. */
export function verdictOf(fair: number, price: number): Verdict | null {
    if (!(fair > 0) || !(price > 0)) return null;
    // Rounded so that exactly 15% is not read as 14.999…%.
    const upside = Math.round((fair / price - 1) * 1e6) / 1e6;
    if (upside >= VERDICT_LIMITS.strongBuy) return 'strongBuy';
    if (upside >= VERDICT_LIMITS.accumulate) return 'accumulate';
    return upside <= VERDICT_LIMITS.sell ? 'sell' : 'hold';
}
