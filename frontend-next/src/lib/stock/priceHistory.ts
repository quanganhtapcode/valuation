export interface StockHistoryRow {
    time?: string;
    date?: string;
    open: number;
    high: number;
    low: number;
    close: number;
    volume: number;
}

export interface StockHistoryPayload { success: boolean; data: StockHistoryRow[] }

/** Decode the bandwidth-saving table format; accept existing row responses too. */
export function decodePriceHistory(raw: unknown): StockHistoryPayload | null {
    if (!raw || typeof raw !== 'object') return null;
    const payload = raw as Record<string, unknown>;
    if (payload.success === false || !Array.isArray(payload.data)) return null;
    if (payload.columns === undefined) {
        if (!payload.data.every(row => row && typeof row === 'object' && !Array.isArray(row))) return null;
        return { ...payload, success: true, data: payload.data as StockHistoryRow[] };
    }
    const columns = payload.columns;
    const required = ['date', 'open', 'high', 'low', 'close', 'volume'];
    if (!Array.isArray(columns) || columns.length !== required.length
        || !required.every(field => columns.includes(field))) return null;
    const [date, open, high, low, close, volume] = required.map(field => columns.indexOf(field));
    const rows: StockHistoryRow[] = [];
    for (const values of payload.data) {
        if (!Array.isArray(values) || values.length !== columns.length) return null;
        if (typeof values[date] !== 'string' || !Number.isFinite(values[open])
            || !Number.isFinite(values[high]) || !Number.isFinite(values[low])
            || !Number.isFinite(values[close]) || !Number.isFinite(values[volume])) return null;
        rows.push({
            date: values[date], open: values[open], high: values[high], low: values[low],
            close: values[close], volume: values[volume],
        });
    }
    return { ...payload, success: true, data: rows };
}
