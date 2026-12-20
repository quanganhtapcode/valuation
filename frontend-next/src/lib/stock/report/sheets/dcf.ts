import ExcelJS from 'exceljs';
import { I } from '../layout';
import { DARK, GRAND_TOTAL_BG, HEADER_BG, TOTAL_BG, colLetter, sectionHeader, toNumber } from '../style';

// Sheet is 'FCFE Model' or 'FCFF Model'. Inputs link to Assumptions; the
// projection runs left to right, one column per forecast year.

const NOTE_STYLE: Partial<ExcelJS.Font> = { italic: true, color: { argb: '64748B' }, size: 9 };

export interface DCFRows { value: number }

export function buildDCFSheet(sheet: ExcelJS.Worksheet, type: 'FCFE' | 'FCFF', valuationResults: Record<string, unknown>, years: number): DCFRows {
    const isFCFE = type === 'FCFE';
    const diagnostics = valuationResults.model_diagnostics as Record<string, { applicable: boolean }> | undefined;
    const applicable = diagnostics?.[isFCFE ? 'fcfe' : 'fcff']?.applicable !== false;
    const details = (valuationResults?.[isFCFE ? 'fcfe_details' : 'fcff_details'] as Record<string, unknown>) ?? {};
    const rateRow = isFCFE ? I.ke : I.wacc;
    const rateLabel = isFCFE ? 'Cost of Equity (Ke)' : 'WACC';
    const first = 3;                       // first forecast column (C)
    const lastYearCol = first + years - 1;
    const noteCol = lastYearCol + 1;
    const lastCol = noteCol;
    const L = (col: number) => colLetter(col);
    const yearNow = new Date().getFullYear();

    sheet.mergeCells(1, 1, 1, lastCol);
    const t = sheet.getCell(1, 1);
    t.value = isFCFE ? 'Free Cash Flow to Equity (FCFE) — DCF Model' : 'Free Cash Flow to Firm (FCFF) — DCF Model';
    t.fill = { type: 'pattern', pattern: 'solid', fgColor: { argb: DARK } };
    sheet.getCell(2, 1).value = applicable
        ? 'Cash-flow components in VND billion; projections in VND per share. Edit inputs on the Assumptions sheet.'
        : 'Not applicable: CFO-based DCF is excluded for banks, brokers, insurers, funds and companies with negative equity.';

    const header = (row: number, labels: (string | number)[], startCol = 1) => {
        labels.forEach((h, i) => {
            const c = sheet.getCell(row, startCol + i);
            c.value = h;
            c.fill = { type: 'pattern', pattern: 'solid', fgColor: { argb: HEADER_BG } };
        });
    };
    const note = (row: number, text: string) => {
        const c = sheet.getCell(row, noteCol);
        c.value = text;
        c.font = NOTE_STYLE;
    };
    const valueRow = (row: number, label: string, formula: string, fmt: string, opts: { total?: boolean; grand?: boolean; result?: number; noteText?: string } = {}) => {
        sheet.getCell(row, 1).value = label;
        const c = sheet.getCell(row, 2);
        c.value = opts.result != null ? { formula, result: opts.result } : { formula };
        c.numFmt = fmt;
        if (opts.total || opts.grand) {
            sheet.getCell(row, 1).font = { bold: true };
            c.fill = { type: 'pattern', pattern: 'solid', fgColor: { argb: opts.grand ? GRAND_TOTAL_BG : TOTAL_BG } };
        }
        if (opts.noteText) note(row, opts.noteText);
    };

    // ── Step 1: base cash flow ───────────────────────────────────────────
    sectionHeader(sheet, 4, `Step 1: Base-year ${type}`, lastCol);
    header(5, ['Component', 'VND bn']);
    header(5, ['Note'], noteCol);
    sheet.getCell(5, noteCol).alignment = { horizontal: 'left' };
    const comps: [string, number, string][] = isFCFE ? [
        ['Operating cash flow (CFO)', I.fcfe_netIncome, '(+) CFO already includes D&A and working capital'],
        ['Depreciation & amortisation', I.fcfe_depreciation, '(+) non-cash charge added back'],
        ['Change in working capital', I.fcfe_workingCapital, '(−) increase in working capital'],
        ['Capital expenditure', I.fcfe_capex, '(−) investment in fixed assets'],
        ['Net borrowing', I.fcfe_netBorrowing, '(+) new debt minus repayments'],
    ] : [
        ['Operating cash flow (CFO)', I.fcff_netIncome, '(+) CFO already includes D&A and working capital'],
        ['Interest × (1 − tax)', I.fcff_interestAfterTax, '(+) after-tax interest cost'],
        ['Depreciation & amortisation', I.fcff_depreciation, '(+) non-cash charge added back'],
        ['Change in working capital', I.fcff_workingCapital, '(−) increase in working capital'],
        ['Capital expenditure', I.fcff_capex, '(−) investment in fixed assets'],
    ];
    let r = 6;
    const c0 = r;
    comps.forEach(([label, src, text]) => {
        valueRow(r, label, `=Assumptions!B${src}`, '#,##0.00', { noteText: text });
        sheet.getCell(r, 1).alignment = { indent: 1 };
        r++;
    });
    const sharesRow = r;
    valueRow(r, 'Shares outstanding', `=Assumptions!B${I.sharesOutstanding}`, '#,##0');
    sheet.getCell(r, 1).alignment = { indent: 1 };
    r++;
    const baseRow = r;
    const baseFml = isFCFE
        ? `=IF(B${sharesRow}>0,(B${c0}+B${c0 + 1}-B${c0 + 2}-B${c0 + 3}+B${c0 + 4})*1000000000/B${sharesRow},0)`
        : `=IF(B${sharesRow}>0,(B${c0}+B${c0 + 1}+B${c0 + 2}-B${c0 + 3}-B${c0 + 4})*1000000000/B${sharesRow},0)`;
    const baseCached = details['base_cashflow_per_share'] ?? details['baseFCFE'] ?? details['baseFCFF'];
    valueRow(r, `Base ${type} per share (VND)`, baseFml, '#,##0', { total: true, result: baseCached != null ? toNumber(baseCached) : undefined });
    r += 2;

    // ── Step 2: rates ────────────────────────────────────────────────────
    sectionHeader(sheet, r, 'Step 2: Discount rate and growth', lastCol);
    r++;
    const rateR = r;
    valueRow(r, rateLabel, `=Assumptions!B${rateRow}`, '0.00%', { noteText: 'Linked to Assumptions' });
    r++;
    const g1R = r;
    valueRow(r, 'Year-1 growth (g₁)', `=Assumptions!B${I.growthHigh}`, '0.00%', { noteText: 'Fades linearly toward gₙ' });
    r++;
    const gTR = r;
    valueRow(r, 'Terminal growth (gₙ)', `=MAX(0,IF(Assumptions!B${I.growthTerminal}>=B${rateR},B${rateR}-0.01,Assumptions!B${I.growthTerminal}))`, '0.00%',
        { noteText: 'Capped 1 pt below the discount rate' });
    r += 2;

    // ── Step 3: projection, years across ─────────────────────────────────
    sectionHeader(sheet, r, `Step 3: ${years}-year projection (VND per share)`, lastCol);
    r++;
    header(r, ['', 'Base']);
    for (let y = 1; y <= years; y++) {
        const c = sheet.getCell(r, first + y - 1);
        c.value = yearNow + y;
        c.numFmt = '0"F"';
        c.fill = { type: 'pattern', pattern: 'solid', fgColor: { argb: HEADER_BG } };
    }
    header(r, [''], noteCol);
    r++;
    const periodR = r, growthR = r + 1, cfR = r + 2, dfR = r + 3, pvR = r + 4;
    sheet.getCell(periodR, 1).value = 'Period';
    sheet.getCell(growthR, 1).value = 'Growth rate';
    sheet.getCell(cfR, 1).value = `${type} per share`;
    sheet.getCell(dfR, 1).value = 'Discount factor';
    sheet.getCell(pvR, 1).value = 'Present value';
    const base = sheet.getCell(cfR, 2);
    base.value = { formula: `=B${baseRow}` };
    base.numFmt = '#,##0';
    for (let y = 1; y <= years; y++) {
        const col = first + y - 1, c = L(col), prev = L(col - 1);
        const p = sheet.getCell(periodR, col); p.value = y; p.numFmt = '0';
        const g = sheet.getCell(growthR, col);
        g.value = { formula: `=$B$${g1R}+($B$${gTR}-$B$${g1R})*(${c}${periodR}-1)/${years}` }; g.numFmt = '0.00%';
        const cf = sheet.getCell(cfR, col);
        cf.value = { formula: `=${prev}${cfR}*(1+${c}${growthR})` }; cf.numFmt = '#,##0';
        const df = sheet.getCell(dfR, col);
        df.value = { formula: `=IF($B$${rateR}>0,1/(1+$B$${rateR})^${c}${periodR},0)` }; df.numFmt = '0.0000';
        const pv = sheet.getCell(pvR, col);
        pv.value = { formula: `=${c}${cfR}*${c}${dfR}` }; pv.numFmt = '#,##0';
        pv.fill = { type: 'pattern', pattern: 'solid', fgColor: { argb: TOTAL_BG } };
    }
    sheet.getCell(pvR, 1).font = { bold: true };
    note(growthR, 'g₁ + (gₙ − g₁) × (t − 1) / N');
    note(dfR, '1 / (1 + rate)^t');
    r = pvR + 2;

    // ── Step 4: terminal value ───────────────────────────────────────────
    sectionHeader(sheet, r, 'Step 4: Terminal value (Gordon growth)', lastCol);
    r++;
    const tvfR = r;
    valueRow(r, `Year ${years + 1} ${type} per share`, `=${L(lastYearCol)}${cfR}*(1+B${gTR})`, '#,##0', { noteText: `Year ${years} × (1 + gₙ)` });
    r++;
    const tvR = r;
    valueRow(r, 'Terminal value', `=IF(B${rateR}>0,B${tvfR}/(B${rateR}-B${gTR}),0)`, '#,##0', { noteText: `÷ (${rateLabel} − gₙ)` });
    r++;
    const pvTvR = r;
    valueRow(r, 'PV of terminal value', `=IF(B${rateR}>0,B${tvR}/(1+B${rateR})^${years},0)`, '#,##0', { total: true, noteText: `÷ (1 + ${rateLabel})^${years}` });
    r += 2;

    // ── Step 5: value per share ──────────────────────────────────────────
    sectionHeader(sheet, r, `Step 5: Intrinsic value per share — ${type}`, lastCol);
    r++;
    const sumR = r;
    valueRow(r, `Sum of PV, years 1–${years}`, `=SUM(${L(first)}${pvR}:${L(lastYearCol)}${pvR})`, '#,##0');
    r++;
    const pvRefR = r;
    valueRow(r, 'PV of terminal value', `=B${pvTvR}`, '#,##0');
    r++;
    const intrinsicR = r;
    const vals = (valuationResults?.['valuations'] as Record<string, unknown>) ?? {};
    const intrinsicCached = isFCFE ? (vals['fcfe'] ?? details['shareValue']) : details['enterprise_value_per_share'];
    valueRow(r, isFCFE ? 'Equity value per share (VND)' : 'Enterprise value per share (VND)',
        applicable ? `=IF(AND(B${rateR}>0,B${sharesRow}>0,B${baseRow}>0),B${sumR}+B${pvRefR},0)` : '=0', '#,##0',
        { grand: isFCFE, total: !isFCFE, result: intrinsicCached != null ? (applicable ? toNumber(intrinsicCached) : 0) : undefined });
    r++;
    let equityR = intrinsicR;
    if (!isFCFE) {
        const netDebtR = r;
        sheet.getCell(r, 1).value = 'Less: net debt per share (VND)';
        const nd = sheet.getCell(r, 2);
        nd.value = toNumber(details['net_debt_per_share'], 0);
        nd.numFmt = '#,##0';
        note(r, 'Negative = net cash');
        r++;
        equityR = r;
        const cached = toNumber(vals['fcff'], 0);
        valueRow(r, 'Equity value per share (VND)', applicable ? `=IF(B${baseRow}>0,MAX(0,B${intrinsicR}-B${netDebtR}),0)` : '=0', '#,##0',
            { grand: true, result: cached > 0 ? cached : undefined });
        r++;
    }
    const priceR = r;
    valueRow(r, 'Current price (VND)', `=Assumptions!B${I.currentPrice}`, '#,##0');
    r++;
    valueRow(r, 'Upside / (downside)', `=IF(B${priceR}>0,(B${equityR}-B${priceR})/B${priceR},0)`, '+0.00%;-0.00%');
    sheet.getCell(r, 1).font = { bold: true };

    sheet.getColumn(1).width = 40;
    sheet.getColumn(2).width = 16;
    for (let col = first; col <= lastYearCol; col++) sheet.getColumn(col).width = 12;
    sheet.getColumn(noteCol).width = 48;
    return { value: equityR };
}
