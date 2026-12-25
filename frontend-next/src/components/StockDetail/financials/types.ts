// ── Types ─────────────────────────────────────────────────────────────────────

export type DisplayMode = 'annual' | 'quarterly';
export type ReportType = 'key_stats' | 'income' | 'balance' | 'cashflow' | 'ratios' | 'notes';
export type DisplayUnit = 'billions' | 'trillions';

export interface FinancialsTabProps {
    symbol: string;
    period?: 'quarter' | 'year';
    setPeriod?: (p: 'quarter' | 'year') => void;
    initialOverviewData?: any;
    onDownloadExcel?: () => void;
}

// ── Tab Configuration ─────────────────────────────────────────────────────────
// TABS and DISPLAY_UNITS are defined inside the component to support i18n

/** One line of a statement. An empty key is a heading; '0' is a line the source always reports as zero. */
export interface LayoutRow {
    key: string;
    label: string;
    indent: number;
    unit?: 'number' | 'percent';
}
