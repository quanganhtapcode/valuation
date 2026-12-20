

export interface StatementRow {
    key: string;
    label: string;
    indent: number;
    isTotal?: boolean;
    isGrandTotal?: boolean;
    isComputed?: boolean;  // margin / ratio row — italic, separated
    isEPS?: boolean;       // no divide by 1e9
    isFCF?: boolean;       // FCF computed row
}

export interface HistoricalData {
    income:   Record<string, unknown>[];
    balance:  Record<string, unknown>[];
    cashflow: Record<string, unknown>[];
    years:    number[];
}

// coord registry: sheetName → field → {col, row}
export type CoordRegistry = Record<string, Record<string, { col: number; row: number }>>;

// ─── Row definitions ──────────────────────────────────────────────────────────
export const IS_ROWS: StatementRow[] = [
    { key: 'isa1',  label: 'Net Revenue',                      indent: 0, isTotal: true },
    { key: 'isa4',  label: 'Cost of Revenue',                  indent: 1 },
    { key: 'isa5',  label: 'Gross Profit',                     indent: 0, isTotal: true },
    { key: 'isa9',  label: 'Selling Expenses',                 indent: 1 },
    { key: 'isa10', label: 'G&A Expenses',                     indent: 1 },
    { key: 'isa11', label: 'Operating Income (EBIT)',          indent: 0, isTotal: true },
    { key: 'isa8',  label: 'Interest Expense',                 indent: 1 },
    { key: 'isa16', label: 'Pre-tax Income (EBT)',             indent: 0, isTotal: true },
    { key: 'isa19', label: 'Income Tax',                       indent: 1 },
    { key: 'isa20', label: 'Net Income',                       indent: 0, isGrandTotal: true },
    { key: 'isa22', label: 'Net Income (Parent Co.)',          indent: 0, isGrandTotal: true },
    { key: 'isa23', label: 'EPS Basic (VND)',                  indent: 0, isEPS: true },
    // computed margins separated by blank row
    { key: 'gross_margin', label: 'Gross Margin',             indent: 0, isComputed: true },
    { key: 'ebit_margin',  label: 'EBIT Margin',              indent: 0, isComputed: true },
    { key: 'net_margin',   label: 'Net Margin',               indent: 0, isComputed: true },
];

export const BS_ROWS: StatementRow[] = [
    // Assets
    { key: 'bsa2',  label: 'Cash & Equivalents',              indent: 1 },
    { key: 'bsa5',  label: 'Short-term Investments',          indent: 1 },
    { key: 'bsa8',  label: 'Accounts Receivable',             indent: 1 },
    { key: 'bsa15', label: 'Inventories',                     indent: 1 },
    { key: 'bsa1',  label: 'Total Current Assets',            indent: 0, isTotal: true },
    { key: 'bsa29', label: 'PP&E (Net)',                      indent: 1 },
    { key: 'bsa43', label: 'Long-term Investments',           indent: 1 },
    { key: 'bsa23', label: 'Total Long-term Assets',          indent: 0, isTotal: true },
    { key: 'bsa53', label: 'Total Assets',                    indent: 0, isGrandTotal: true },
    // Liabilities
    { key: 'bsa56', label: 'Short-term Borrowings',           indent: 1 },
    { key: 'bsa57', label: 'Accounts Payable',                indent: 1 },
    { key: 'bsa55', label: 'Total Current Liabilities',       indent: 0, isTotal: true },
    { key: 'bsa71', label: 'Long-term Borrowings',            indent: 1 },
    { key: 'bsa67', label: 'Total Long-term Liabilities',     indent: 0, isTotal: true },
    { key: 'bsa54', label: 'Total Liabilities',               indent: 0, isGrandTotal: true },
    // Equity
    { key: 'bsa80', label: "Paid-in Capital",                 indent: 1 },
    { key: 'bsa90', label: 'Retained Earnings',               indent: 1 },
    { key: 'bsa78', label: "Owner's Equity",                  indent: 0, isTotal: true },
    { key: 'bsa96', label: 'Total Liabilities + Equity',      indent: 0, isGrandTotal: true },
];

export const CF_ROWS: StatementRow[] = [
    { key: 'cfa1',  label: 'Profit Before Tax',               indent: 1 },
    { key: 'cfa2',  label: 'Depreciation & Amortization',     indent: 1 },
    { key: 'cfa18', label: 'Net Operating Cash Flow',         indent: 0, isTotal: true },
    { key: 'cfa19', label: 'Capital Expenditure (CapEx)',      indent: 1 },
    { key: 'cfa26', label: 'Net Investing Cash Flow',         indent: 0, isTotal: true },
    { key: 'cfa29', label: 'Proceeds from Borrowings',        indent: 1 },
    { key: 'cfa30', label: 'Repayment of Borrowings',         indent: 1 },
    { key: 'cfa32', label: 'Dividends Paid',                  indent: 1 },
    { key: 'cfa34', label: 'Net Financing Cash Flow',         indent: 0, isTotal: true },
    { key: 'fcf',   label: 'Free Cash Flow (FCF)',            indent: 0, isFCF: true },
];

// ─── Inputs sheet row map ─────────────────────────────────────────────────────
export const I = {
    currentPrice: 7, eps: 8, bvps: 9, pe: 10, pb: 11,
    roe: 12, roa: 13, marketCap: 14, sharesOutstanding: 15,
    revPerShare: 26,
    growthHigh: 19, growthTerminal: 20, ke: 21, wacc: 22, dcfYears: 23,
    peMultiple: 27, pbMultiple: 28, psMultiple: 29,
    fcfe_netIncome: 33, fcfe_depreciation: 34, fcfe_workingCapital: 35,
    fcfe_capex: 36, fcfe_netBorrowing: 37,
    fcff_netIncome: 43, fcff_interestAfterTax: 44, fcff_depreciation: 45,
    fcff_workingCapital: 46, fcff_capex: 47,
    grahamValue: 52, peEPS: 25,
    wFCFE: 57, wFCFF: 58, wPE: 59, wPB: 60, wGraham: 61, wPS: 62,
    peerPE: 66, peerPB: 67, roeUsed: 68, stableGrowth: 69, fundPE: 70, fundPB: 71, fundPEOn: 72, fundPBOn: 73,
};

// Keep the downloadable model aligned with the platform DCF horizon.
export const PROJ_YEARS = 5;

// ─── Main class ───────────────────────────────────────────────────────────────
