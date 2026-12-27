// ── Key Metrics Config ────────────────────────────────────────────────────────
// Keys are computed in buildKeyStatsData() — some come from overviewData,
// others are derived from the latest income/balance/cashflow rows.

export const NORMAL_KEY_METRICS: { key: string; label: string; section: string; isPct?: boolean; indent?: boolean }[] = [
    { key: 'market_cap',          label: 'Market Cap',          section: 'overview' },
    { key: '_cash',               label: 'Cash',                section: 'overview' },
    { key: '_total_debt',         label: 'Debt',                section: 'overview' },
    { key: '_enterprise_value',   label: 'Enterprise Value',    section: 'overview' },
    { key: '_revenue',            label: 'Revenue',             section: 'income' },
    { key: 'revenue_growth',      label: '% Growth',            isPct: true, indent: true, section: 'income' },
    { key: '_gross_profit',       label: 'Gross Profit',        section: 'income' },
    { key: 'gross_margin',        label: '% Margin',            isPct: true, indent: true, section: 'income' },
    { key: '_net_income',         label: 'Net Income',          section: 'income' },
    { key: 'net_profit_margin',   label: '% Margin',            isPct: true, indent: true, section: 'income' },
    { key: 'eps',                 label: 'EPS',                 section: 'eps' },
    { key: 'profit_growth',       label: '% Growth',            isPct: true, indent: true, section: 'eps' },
    { key: '_operating_cf',       label: 'Operating Cash Flow', section: 'cashflow' },
    { key: '_capex',              label: 'CapEx',               section: 'cashflow' },
    { key: '_free_cash_flow',     label: 'Free Cash Flow',      section: 'cashflow' },
];

export const BANK_KEY_METRICS: { key: string; label: string; section: string; isPct?: boolean; indent?: boolean; isMultiple?: boolean }[] = [
    { key: 'market_cap', label: 'Market Cap', section: 'overview' },
    { key: 'enterprise_value', label: 'Enterprise Value', section: 'overview' },
    { key: '_net_income', label: 'Net Income', section: 'income' },
    { key: 'nim', label: 'NIM', isPct: true, section: 'income' },
    { key: 'cir', label: 'CIR (Cost-to-Income)', isPct: true, section: 'income' },
    { key: 'eps', label: 'EPS (TTM)', isMultiple: true, section: 'income' },
    { key: 'profit_growth', label: '  Profit Growth', isPct: true, indent: true, section: 'income' },
    { key: 'casa', label: 'CASA Ratio', isPct: true, section: 'balance' },
    { key: 'npl', label: 'NPL Ratio', isPct: true, section: 'balance' },
    { key: 'ldr', label: 'LDR (Loans/Deposits)', isPct: true, section: 'balance' },
    { key: 'roe', label: 'ROE', isPct: true, section: 'ratios' },
    { key: 'roa', label: 'ROA', isPct: true, section: 'ratios' },
    { key: 'pe', label: 'P/E Ratio', isMultiple: true, section: 'ratios' },
    { key: 'pb', label: 'P/B Ratio', isMultiple: true, section: 'ratios' },
];

export const RATIOS_SECTIONS = [
    {
        title: 'Valuation',
        rows: [
            { key: 'current_price', label: 'Stock Price' },
            { key: 'price', label: 'Market Price' },
            { key: 'outstanding_share', label: 'Shares Outstanding' },
            { key: 'shares_outstanding', label: 'Shares Outstanding' },
            { key: 'market_cap', label: 'Market Cap' },
            { key: 'tev', label: 'Total Enterprise Value (TEV)' },
        ]
    },
    {
        title: 'Trailing Valuation',
        rows: [
            { key: 'pe', label: 'P/E Ratio', isMultiple: true },
            { key: 'price_to_earnings', label: 'P/E Ratio', isMultiple: true },
            { key: 'pb', label: 'P/B Ratio', isMultiple: true },
            { key: 'price_to_book', label: 'P/B Ratio', isMultiple: true },
            { key: 'ps', label: 'P/S Ratio', isMultiple: true },
            { key: 'price_to_sales', label: 'P/S Ratio', isMultiple: true },
            { key: 'pcf', label: 'P/CF Ratio', isMultiple: true },
            { key: 'p_cash_flow', label: 'Price to Cash Flow', isMultiple: true },
            { key: 'price_to_cash_flow', label: 'Price to Cash Flow', isMultiple: true },
            { key: 'ev_to_ebitda', label: 'EV/EBITDA', isMultiple: true },
            { key: 'ev_ebitda', label: 'EV/EBITDA', isMultiple: true },
            { key: 'dividend_yield', label: 'Dividend Yield', isPct: true },
            { key: 'buyback_yield', label: 'Buyback Yield', isPct: true },
            { key: 'fcf_yield', label: 'FCF Yield', isPct: true },
        ]
    },
    {
        title: 'Profitability',
        rows: [
            { key: 'roe', label: 'ROE', isPct: true },
            { key: 'roa', label: 'ROA', isPct: true },
            { key: 'roic', label: 'ROIC', isPct: true },
            { key: 'net_profit_margin', label: 'Net Profit Margin', isPct: true },
            { key: 'gross_profit_margin', label: 'Gross Profit Margin', isPct: true },
            { key: 'ebit_margin', label: 'EBIT Margin', isPct: true },
            { key: 'pre_tax_margin', label: 'Pre-Tax Margin', isPct: true },
        ]
    },
    {
        title: 'Financial Health',
        rows: [
            { key: 'current_ratio', label: 'Current Ratio', isMultiple: true },
            { key: 'quick_ratio', label: 'Quick Ratio', isMultiple: true },
            { key: 'cash_ratio', label: 'Cash Ratio', isMultiple: true },
            { key: 'debt_to_equity', label: 'Debt-to-Equity', isMultiple: true },
            { key: 'debt_equity', label: 'Debt/Equity', isMultiple: true },
            { key: 'financial_leverage', label: 'Financial Leverage', isMultiple: true },
            { key: 'interest_coverage', label: 'Interest Coverage', isMultiple: true },
            { key: 'asset_turnover', label: 'Asset Turnover', isMultiple: true },
            { key: 'inventory_turnover', label: 'Inventory Turnover', isMultiple: true },
            { key: 'receivables_turnover', label: 'Receivables Turnover', isMultiple: true },
        ]
    },
    {
        title: 'Other',
        rows: [
            { key: 'free_cash_flow', label: 'Free Cash Flow' },
            { key: 'ebitda', label: 'EBITDA' },
            { key: 'nopat', label: 'NOPAT' },
            { key: 'book_value', label: 'Book Value' },
            { key: 'bvps', label: 'Book Value Per Share' },
            { key: 'eps', label: 'EPS' },
        ]
    }
];

/** Chinese ratio names; a ratio not listed keeps its English name. */
const RATIO_NAMES_CN: Record<string, string> = {
    'Stock Price': '股价',
    'Market Price': '市场价格',
    'Shares Outstanding': '流通股数',
    'Market Cap': '市值',
    'Total Enterprise Value (TEV)': '企业总价值（TEV）',
    'P/E Ratio': '市盈率 P/E',
    'P/B Ratio': '市净率 P/B',
    'P/S Ratio': '市销率 P/S',
    'P/CF Ratio': '市现率 P/CF',
    'Price to Cash Flow': '市现率',
    'Dividend Yield': '股息率',
    'Buyback Yield': '回购收益率',
    'FCF Yield': '自由现金流收益率',
    'Net Profit Margin': '净利率',
    'Gross Profit Margin': '毛利率',
    'EBIT Margin': 'EBIT 利润率',
    'Pre-Tax Margin': '税前利润率',
    'Current Ratio': '流动比率',
    'Quick Ratio': '速动比率',
    'Cash Ratio': '现金比率',
    'Debt-to-Equity': '负债权益比',
    'Debt/Equity': '负债权益比',
    'Financial Leverage': '财务杠杆',
    'Interest Coverage': '利息保障倍数',
    'Asset Turnover': '资产周转率',
    'Inventory Turnover': '存货周转率',
    'Receivables Turnover': '应收账款周转率',
    'Free Cash Flow': '自由现金流',
    'Book Value': '账面价值',
    'Book Value Per Share': '每股账面价值',
};

export const RATIOS_SECTIONS_CN = RATIOS_SECTIONS.map(section => ({
    ...section, title: { 'Financial Health': '财务健康', Other: '其他' }[section.title] ?? section.title,
    rows: section.rows.map(row => ({ ...row, label: RATIO_NAMES_CN[row.label] ?? row.label })),
}));
