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
        label = String(year);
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

type Line = { key: string; unit?: 'number' | 'percent'; isPct?: boolean; isMultiple?: boolean };

/** Text of one cell. In statements a line the company did not report is 0 from 2018 on, as in the Excel export. */
export function cellText(row: Record<string, any>, line: Line, divisor: number, statement = false): string {
    if (statement && !line.key) return '';
    const raw = row[line.key];
    if (raw === null || raw === undefined || raw === '') {
        return statement && Number(row.year) >= 2018 ? '0' : '-';
    }
    const value = Number(raw);
    if (Number.isNaN(value)) return '-';
    if (line.isPct || line.unit === 'percent') return Math.abs(value) < 0.0001 ? (statement ? '0' : '-') : fmtPct(value);
    if (line.isMultiple) return Math.abs(value) < 0.001 ? '-' : value.toFixed(value % 1 === 0 ? 0 : 2);
    if (Math.abs(value) < 0.01) return statement ? '0' : '-';
    if (line.unit === 'number') return formatNumber(value, { maximumFractionDigits: 0 });
    const amount = value / divisor;
    const text = fmt(amount, Math.abs(amount) >= 1000 ? 0 : Math.abs(amount) >= 10 ? 1 : 2);
    // Small but real amounts must not look like missing ones.
    return text === '-' ? (value < 0 ? '>-0.01' : '<0.01') : text;
}
