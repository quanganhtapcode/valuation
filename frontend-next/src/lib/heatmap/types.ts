/** Prime and Standard are the two HOSE boards. */
export type HeatmapMarket = 'PRIME' | 'STANDARD' | 'UPCOM';

export function heatmapPath(market: HeatmapMarket): string {
    return `market/heatmap?${market === 'UPCOM' ? 'exchange' : 'board'}=${market}&limit=200`;
}

export interface HeatmapStock {
    ticker: string;
    cap: number;
    change: number;
    price: number;
    name: string;
    sector: string;
}

export interface HeatmapSector {
    name: string;
    shortName: string;
    totalCap: number;
    avgChange: number;
    stocks: HeatmapStock[];
}

export interface HeatmapData {
    sectors: HeatmapSector[];
}
