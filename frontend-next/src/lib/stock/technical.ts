import { useEffect, useState } from 'react';
import { API } from '../api/core';
import { apiFetch } from '../api/fetch';

export type TechnicalTimeframe = '1h' | '1d' | '1w';

export type TechnicalRating = string | null | undefined;

export interface TechnicalSignal {
    name?: string;
    value?: number | null;
    rating?: TechnicalRating;
}

export interface TechnicalPivot {
    pivotPoint?: number | null;
    resistance1?: number | null;
    resistance2?: number | null;
    resistance3?: number | null;
    support1?: number | null;
    support2?: number | null;
    support3?: number | null;
    fibResistance1?: number | null;
    fibResistance2?: number | null;
    fibResistance3?: number | null;
    fibSupport1?: number | null;
    fibSupport2?: number | null;
    fibSupport3?: number | null;
}

interface TechnicalFrameData {
    timeFrame?: string;
    sessionDate?: string;
    source?: string;
    movingAverages?: TechnicalSignal[];
    oscillators?: TechnicalSignal[];
    gaugeMovingAverage?: { rating?: TechnicalRating; values?: Record<string, number> };
    gaugeOscillator?: { rating?: TechnicalRating; values?: Record<string, number> };
    gaugeSummary?: { rating?: TechnicalRating; values?: Record<string, number> };
    pivot?: TechnicalPivot;
    price?: number | null;
    matchTime?: string | null;
}

export interface TechnicalApiResponse {
    success?: boolean;
    symbol?: string;
    timeframe?: string;
    fetched_at_utc?: string;
    serverDateTime?: string;
    data?: TechnicalFrameData;
}

export async function fetchStockTechnical(
    symbol: string,
    timeframe: TechnicalTimeframe,
    signal: AbortSignal,
): Promise<TechnicalApiResponse | null> {
    const response = await apiFetch(API.STOCK_TECHNICAL(symbol, timeframe), { signal });
    if (!response.ok) return null;
    const snapshot: TechnicalApiResponse = await response.json();
    return snapshot?.success && snapshot.data ? snapshot : null;
}

export function useDailyTechnical(symbol: string, enabled: boolean) {
    const [result, setResult] = useState<{ symbol: string; snapshot: TechnicalApiResponse | null }>();

    useEffect(() => {
        if (!enabled) return;
        const controller = new AbortController();
        let inFlight = false;
        const load = async () => {
            if (inFlight || controller.signal.aborted || document.visibilityState !== 'visible') return;
            inFlight = true;
            try {
                const snapshot = await fetchStockTechnical(symbol, '1d', controller.signal);
                if (!controller.signal.aborted) setResult({ symbol, snapshot });
            } catch {
                if (!controller.signal.aborted) setResult({ symbol, snapshot: null });
            } finally {
                inFlight = false;
            }
        };

        void load();
        const timer = window.setInterval(load, 60_000);
        document.addEventListener('visibilitychange', load);
        return () => {
            controller.abort();
            window.clearInterval(timer);
            document.removeEventListener('visibilitychange', load);
        };
    }, [enabled, symbol]);

    return result?.symbol === symbol ? result.snapshot : undefined;
}
