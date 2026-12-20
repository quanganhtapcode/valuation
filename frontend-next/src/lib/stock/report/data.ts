import { apiFetch } from '@/lib/api/fetch';
import { apiUrl } from '@/lib/api/core';
import { type HistoricalData } from './layout';
import { toNumber } from './style';

// ── Fetch historical statements ──────────────────────────────────────────
export async function fetchHistoricalStatements(symbol: string): Promise<HistoricalData> {
    const fetch3 = async (type: string) => {
        try {
            const resp = await apiFetch(
                apiUrl(`/stocks/${symbol}/financials?type=${type}&period=year&limit=7`),
                { cache: 'no-store' }
            );
            if (!resp.ok) return [];
            const payload = await resp.json();
            const rows: Record<string, unknown>[] = Array.isArray(payload)
                ? payload
                : (Array.isArray(payload?.data) ? payload.data : []);
            return rows;
        } catch {
            return [];
        }
    };

    const [income, balance, cashflow] = await Promise.all([
        fetch3('income'),
        fetch3('balance'),
        fetch3('cashflow'),
    ]);

    // Sort ascending by year; take most recent 5
    const sortAsc = (arr: Record<string, unknown>[]) =>
        [...arr].sort((a, b) => toNumber(a.year) - toNumber(b.year));

    const incomeAsc   = sortAsc(income).slice(-5);
    const balanceAsc  = sortAsc(balance).slice(-5);
    const cashflowAsc = sortAsc(cashflow).slice(-5);

    // Build unified year list (use income years as primary)
    const yearsSet = new Set<number>();
    [...incomeAsc, ...balanceAsc, ...cashflowAsc].forEach(r => {
        const y = toNumber(r.year);
        if (y > 0) yearsSet.add(y);
    });
    const years = Array.from(yearsSet).sort((a, b) => a - b).slice(-5);

    return { income: incomeAsc, balance: balanceAsc, cashflow: cashflowAsc, years };
}


// ── Fetch single latest row (legacy for Inputs sheet DCF seeding) ────────
export async function fetchLatestFinancialReportRow(
    symbol: string,
    type: 'income' | 'cashflow'
): Promise<Record<string, unknown> | null> {
    for (const period of ['quarter', 'year'] as const) {
        try {
            const resp = await apiFetch(
                apiUrl(`/stocks/${symbol}/financials?type=${type}&period=${period}&limit=1`),
                { cache: 'no-store' }
            );
            if (!resp.ok) continue;
            const payload = await resp.json();
            const rows: Record<string, unknown>[] = Array.isArray(payload)
                ? payload : (Array.isArray(payload?.data) ? payload.data : []);
            if (rows.length > 0) return rows[0];
        } catch { /* try next */ }
    }
    return null;
}
