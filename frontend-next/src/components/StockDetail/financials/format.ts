import { formatNumber } from '@/lib/api';

export const BANK_SYMBOLS = new Set([
    'VCB','BID','CTG','TCB','MBB','ACB','VPB','HDB','SHB','STB',
    'TPB','LPB','MSB','OCB','EIB','ABB','NAB','PGB','VAB','VIB',
    'SSB','BAB','KLB','BVB','KBS','SGB','NVB'
]);

// ── Helpers ───────────────────────────────────────────────────────────────────

export function fmt(v: number | null | undefined, decimals = 0): string {
    if (v === null || v === undefined || Number.isNaN(v)) return '-';
    const absV = Math.abs(v);
    if (absV < 0.01) return '-';
    const sign = v < 0 ? '-' : '';
    return `${sign}${formatNumber(absV, { maximumFractionDigits: decimals, minimumFractionDigits: 0 })}`;
}

export function fmtPct(v: number | null | undefined, decimals = 1): string {
    if (v === null || v === undefined || Number.isNaN(v)) return '-';
    const displayValue = Math.abs(v) < 2 ? v * 100 : v;
    return `${displayValue.toFixed(decimals)}%`;
}

export function renderPeriod(row: Record<string, any>, isForecast?: boolean): { label: string; isForecast: boolean } {
    const year = row?.year ?? row?.year_report ?? row?.yearReport;
    const quarter = row?.quarter ?? row?.quarter_report ?? row?.quarterReport;
    let label = '-';
    if (quarter && Number(quarter) > 0) {
        label = `Q${quarter}/${year}`;
    } else if (year) {
        label = `12/31/${year}`;
    }
    return { label, isForecast: isForecast ?? row?.is_forecast ?? row?.isForecast ?? false };
}

export function periodSortKey(row: Record<string, any>): number {
    const year = Number(row?.year ?? row?.year_report ?? row?.yearReport ?? 0);
    const quarter = Number(row?.quarter ?? row?.quarter_report ?? row?.quarterReport ?? 0);
    return year * 10 + (quarter || 0);
}

export function isBankStock(symbol: string, overviewData: any): boolean {
    // Primary: vci_company.sqlite isbank flag, already included in overviewData
    if (overviewData?.isbank) return true;
    // Secondary: hardcoded set as fallback before overviewData loads
    if (BANK_SYMBOLS.has(symbol)) return true;
    // Tertiary: NIM > 0 from vci_stats_financial
    const nim = overviewData?.nim ?? overviewData?.net_interest_margin;
    if (nim !== null && nim !== undefined && Number(nim) > 0) return true;
    return false;
}
