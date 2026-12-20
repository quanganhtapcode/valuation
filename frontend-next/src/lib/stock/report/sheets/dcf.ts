import ExcelJS from 'exceljs';
import { I } from '../layout';
import { ACCENT, DARK, HEADER_BG, LIGHT_BG, applyBorders, sectionHeader, toNumber } from '../style';

// ═══════════════════════════════════════════════════════════════════════
// DCF SHEET (FCFE or FCFF)  — shared builder, references Assumptions sheet
// Note: sheet is named 'FCFE Model' or 'FCFF Model', cross-refs use 'Assumptions'
// ═══════════════════════════════════════════════════════════════════════
export function buildDCFSheet(sheet: ExcelJS.Worksheet, type: 'FCFE' | 'FCFF', valuationResults: Record<string, unknown>, years: number) {
    const isFCFE    = type === 'FCFE';
    const diagnostics = valuationResults.model_diagnostics as Record<string, { applicable: boolean }> | undefined;
    const applicable = diagnostics?.[isFCFE ? 'fcfe' : 'fcff']?.applicable !== false;
    const detailsData = isFCFE
        ? (valuationResults?.['fcfe_details'] as Record<string, unknown>)
        : (valuationResults?.['fcff_details'] as Record<string, unknown>);
    const rateRow   = isFCFE ? I.ke   : I.wacc;
    const niRow     = isFCFE ? I.fcfe_netIncome    : I.fcff_netIncome;
    const depRow    = isFCFE ? I.fcfe_depreciation : I.fcff_depreciation;
    const wcRow     = isFCFE ? I.fcfe_workingCapital : I.fcff_workingCapital;
    const cxRow     = isFCFE ? I.fcfe_capex        : I.fcff_capex;
    const label     = isFCFE ? 'FREE CASH FLOW TO EQUITY (FCFE)' : 'FREE CASH FLOW TO FIRM (FCFF)';
    const rateLabel = isFCFE ? 'Cost of Equity — Ke' : 'WACC';

    // Title
    sheet.mergeCells('A1:F1');
    const t = sheet.getCell('A1');
    t.value = `${label} — DISCOUNTED CASH FLOW MODEL`;
    t.font  = { bold: true, size: 15, color: { argb: 'FFFFFF' } };
    t.fill  = { type: 'pattern', pattern: 'solid', fgColor: { argb: DARK } };
    t.alignment = { horizontal: 'center', vertical: 'middle' };
    sheet.getRow(1).height = 30;

    sheet.mergeCells('A2:F2');
    sheet.getCell('A2').value = applicable ? 'Formulas reference the Assumptions sheet. To change assumptions, edit yellow cells in Assumptions.' : 'Not applicable: CFO-based DCF is excluded for banks, brokers, insurers and funds. Use the equity valuation models.';
    sheet.getCell('A2').font  = { italic: true, color: { argb: '64748B' }, size: 9 };
    sheet.getCell('A2').alignment = { horizontal: 'center' };

    // STEP 1: Base Cash Flow
    sectionHeader(sheet, 4, `  STEP 1: BASE YEAR ${type} CALCULATION`, 6);

    const compRows: [string, string, string][] = isFCFE ? [
        ['Operating Cash Flow / CFO (Bn VND)',                 `=Assumptions!B${niRow}`,  '(+) CFO already includes D&A and working capital'],
        ['Depreciation & Amortisation (Bn VND)',`=Assumptions!B${depRow}`, '(+) non-cash charge added back'],
        ['ΔWorking Capital Investment (Bn VND)', `=Assumptions!B${wcRow}`,  '(−) increase in working capital'],
        ['Capital Expenditure (Bn VND)',          `=Assumptions!B${cxRow}`,  '(−) investment in fixed assets'],
        ['Net Borrowing (Bn VND)',               `=Assumptions!B${I.fcfe_netBorrowing}`, '(+) new debt minus repayments'],
    ] : [
        ['Operating Cash Flow / CFO (Bn VND)',                  `=Assumptions!B${niRow}`,  '(+) CFO already includes D&A and working capital'],
        ['Interest × (1 − Tax) (Bn VND)',        `=Assumptions!B${I.fcff_interestAfterTax}`, '(+) after-tax interest cost'],
        ['Depreciation & Amortisation (Bn VND)', `=Assumptions!B${depRow}`, '(+) non-cash charge added back'],
        ['ΔWorking Capital Investment (Bn VND)', `=Assumptions!B${wcRow}`,  '(−) increase in working capital'],
        ['Capital Expenditure (Bn VND)',           `=Assumptions!B${cxRow}`,  '(−) investment in fixed assets'],
    ];

    let r = 5;
    ['Component', 'Amount (Bn VND)', 'Note'].forEach((h, ci) => {
        const c = sheet.getCell(r, ci + 1);
        c.value = h;
        c.font  = { bold: true };
        c.fill  = { type: 'pattern', pattern: 'solid', fgColor: { argb: HEADER_BG } };
        applyBorders(c);
    });
    r++;

    const compStartRow = r;
    compRows.forEach(([lbl, formula, note]) => {
        sheet.getCell(r, 1).value = lbl;
        const vc = sheet.getCell(r, 2);
        vc.value = { formula };
        vc.numFmt = '#,##0.00';
        applyBorders(vc);
        sheet.getCell(r, 3).value = note;
        sheet.getCell(r, 3).font  = { italic: true, color: { argb: '64748B' }, size: 9 };
        r++;
    });

    const sharesRow = r;
    sheet.getCell(r, 1).value = 'Shares Outstanding (for per-share conversion)';
    const sharesCell = sheet.getCell(r, 2);
    sharesCell.value  = { formula: `=Assumptions!B${I.sharesOutstanding}` };
    sharesCell.numFmt = '#,##0';
    applyBorders(sharesCell);
    r++;

    sheet.getCell(r, 1).value = '─'.repeat(60);
    sheet.getCell(r, 1).font  = { color: { argb: 'CBD5E1' } };
    r++;

    // Base FCF per share
    const baseRow = r;
    let baseFml: string;
    if (isFCFE) {
        baseFml = `=IF(B${sharesRow}>0,(B${compStartRow}+B${compStartRow+1}-B${compStartRow+2}-B${compStartRow+3}+B${compStartRow+4})*1000000000/B${sharesRow},0)`;
    } else {
        baseFml = `=IF(B${sharesRow}>0,(B${compStartRow}+B${compStartRow+1}+B${compStartRow+2}-B${compStartRow+3}-B${compStartRow+4})*1000000000/B${sharesRow},0)`;
    }
    sheet.getCell(r, 1).value = `Base ${type} Per Share (Year 0, VND)`;
    sheet.getCell(r, 1).font  = { bold: true };
    const baseCell = sheet.getCell(r, 2);
    const baseCached = detailsData?.['base_cashflow_per_share'] ?? detailsData?.['baseFCFE'] ?? detailsData?.['baseFCFF'];
    baseCell.value  = baseCached != null
        ? { formula: baseFml, result: toNumber(baseCached) }
        : { formula: baseFml };
    baseCell.numFmt = '#,##0';
    baseCell.font   = { bold: true };
    baseCell.fill   = { type: 'pattern', pattern: 'solid', fgColor: { argb: LIGHT_BG } };
    applyBorders(baseCell, 'medium');
    r += 2;

    // STEP 2: Discount Rate
    sectionHeader(sheet, r, '  STEP 2: DISCOUNT RATE & GROWTH ASSUMPTIONS', 6);
    r++;

    const discRateRow = r;
    sheet.getCell(r, 1).value = rateLabel;
    sheet.getCell(r, 1).font  = { bold: true };
    const drCell = sheet.getCell(r, 2);
    drCell.value  = { formula: `=Assumptions!B${rateRow}` };
    drCell.numFmt = '0.00%';
    drCell.fill   = { type: 'pattern', pattern: 'solid', fgColor: { argb: LIGHT_BG } };
    applyBorders(drCell);
    sheet.getCell(r, 3).value = '← edit in Assumptions sheet';
    sheet.getCell(r, 3).font  = { italic: true, color: { argb: '64748B' }, size: 9 };
    r++;

    const growthHighRow = r;
    sheet.getCell(r, 1).value = `Year-1 Growth (g₁), fading toward gₙ`;
    const ghCell = sheet.getCell(r, 2);
    ghCell.value  = { formula: `=Assumptions!B${I.growthHigh}` };
    ghCell.numFmt = '0.00%';
    ghCell.fill   = { type: 'pattern', pattern: 'solid', fgColor: { argb: LIGHT_BG } };
    applyBorders(ghCell);
    r++;

    const growthTermRow = r;
    sheet.getCell(r, 1).value = 'Terminal Growth Rate (gₙ) — Perpetuity';
    const gtCell = sheet.getCell(r, 2);
    gtCell.value  = { formula: `=MAX(0,IF(Assumptions!B${I.growthTerminal}>=B${discRateRow},B${discRateRow}-0.01,Assumptions!B${I.growthTerminal}))` };
    gtCell.numFmt = '0.00%';
    gtCell.fill   = { type: 'pattern', pattern: 'solid', fgColor: { argb: LIGHT_BG } };
    applyBorders(gtCell);
    r += 2;

    // STEP 3: Projection Table
    sectionHeader(sheet, r, `  STEP 3: ${years}-YEAR CASH FLOW PROJECTIONS`, 6);
    r++;

    ['Year', `Projected ${type} (VND)`, 'Formula Note', 'Discount Factor', 'PV of Cash Flow (VND)', 'Cumulative PV'].forEach((h, ci) => {
        const c = sheet.getCell(r, ci + 1);
        c.value = h;
        c.font  = { bold: true };
        c.fill  = { type: 'pattern', pattern: 'solid', fgColor: { argb: HEADER_BG } };
        c.alignment = { horizontal: 'center' };
        applyBorders(c);
    });
    r++;

    const projDataStart = r;
    for (let yr = 1; yr <= years; yr++) {
        sheet.getCell(r, 1).value = yr;
        sheet.getCell(r, 1).alignment = { horizontal: 'center' };
        applyBorders(sheet.getCell(r, 1));

        const fcfCell = sheet.getCell(r, 2);
        // Growth fades linearly from g₁ (year 1) toward gₙ, as in the backend.
        const prev = yr === 1 ? `B${baseRow}` : `B${r - 1}`;
        fcfCell.value  = { formula: `=${prev}*(1+B${growthHighRow}+(B${growthTermRow}-B${growthHighRow})*(A${r}-1)/${years})` };
        fcfCell.numFmt = '#,##0';
        applyBorders(fcfCell);

        sheet.getCell(r, 3).value = `Prior × (1 + g₁ + (gₙ − g₁) × ${yr - 1}/${years})`;
        sheet.getCell(r, 3).font  = { color: { argb: '64748B' }, size: 9, italic: true };

        const dfCell = sheet.getCell(r, 4);
        dfCell.value  = { formula: `=IF(B${discRateRow}>0,1/(1+B${discRateRow})^A${r},0)` };
        dfCell.numFmt = '0.0000';
        applyBorders(dfCell);

        const pvCell = sheet.getCell(r, 5);
        pvCell.value  = { formula: `=B${r}*D${r}` };
        pvCell.numFmt = '#,##0';
        applyBorders(pvCell);
        if (yr % 2 === 0) pvCell.fill = { type: 'pattern', pattern: 'solid', fgColor: { argb: 'F8FAFC' } };

        const cumCell = sheet.getCell(r, 6);
        cumCell.value  = { formula: yr === 1 ? `=E${r}` : `=F${r-1}+E${r}` };
        cumCell.numFmt = '#,##0';
        cumCell.font   = { color: { argb: '475569' } };
        applyBorders(cumCell);
        r++;
    }

    const projDataEnd = r - 1;
    r += 1;

    // STEP 4: Terminal Value
    sectionHeader(sheet, r, '  STEP 4: TERMINAL VALUE (Gordon Growth Model)', 6);
    r++;

    const tvRow = r;
    sheet.getCell(r, 1).value = `Terminal-Year ${type} (Year ${years + 1})`;
    sheet.getCell(r, 3).value = `= Year ${years} FCF × (1 + gₙ)`;
    sheet.getCell(r, 3).font  = { italic: true, color: { argb: '64748B' }, size: 9 };
    const tvYearCell = sheet.getCell(r, 2);
    tvYearCell.value  = { formula: `=B${projDataEnd}*(1+B${growthTermRow})` };
    tvYearCell.numFmt = '#,##0';
    applyBorders(tvYearCell);
    r++;

    const tvGGRow = r;
    sheet.getCell(r, 1).value = 'Terminal Value (Gordon Growth)';
    sheet.getCell(r, 3).value = `= TV Year FCF ÷ (${rateLabel} − gₙ)`;
    sheet.getCell(r, 3).font  = { italic: true, color: { argb: '64748B' }, size: 9 };
    const tvGGCell = sheet.getCell(r, 2);
    tvGGCell.value  = { formula: `=IF(B${discRateRow}>0,B${tvRow}/(B${discRateRow}-B${growthTermRow}),0)` };
    tvGGCell.numFmt = '#,##0';
    applyBorders(tvGGCell);
    r++;

    const pvTvRow = r;
    sheet.getCell(r, 1).value = 'PV of Terminal Value';
    sheet.getCell(r, 3).value = `= TV ÷ (1 + ${rateLabel})^${years}`;
    sheet.getCell(r, 3).font  = { italic: true, color: { argb: '64748B' }, size: 9 };
    const pvTvCell = sheet.getCell(r, 2);
    pvTvCell.value  = { formula: `=IF(B${discRateRow}>0,B${tvGGRow}/(1+B${discRateRow})^${years},0)` };
    pvTvCell.numFmt = '#,##0';
    pvTvCell.fill   = { type: 'pattern', pattern: 'solid', fgColor: { argb: LIGHT_BG } };
    applyBorders(pvTvCell, 'medium');
    r += 2;

    // STEP 5: Intrinsic Value
    sectionHeader(sheet, r, `  STEP 5: INTRINSIC VALUE PER SHARE — ${type}`, 6);
    r++;

    const sumPVRow = r;
    sheet.getCell(r, 1).value = `Sum of PV (Cash Flows, Years 1–${years})`;
    const sumPVCell = sheet.getCell(r, 2);
    sumPVCell.value  = { formula: `=SUM(E${projDataStart}:E${projDataEnd})` };
    sumPVCell.numFmt = '#,##0';
    applyBorders(sumPVCell);
    r++;

    const pvTvRefRow = r;
    sheet.getCell(r, 1).value = 'PV of Terminal Value';
    const pvTvRefCell = sheet.getCell(r, 2);
    pvTvRefCell.value  = { formula: `=B${pvTvRow}` };
    pvTvRefCell.numFmt = '#,##0';
    applyBorders(pvTvRefCell);
    r++;

    sheet.getCell(r, 1).value = '─'.repeat(60);
    sheet.getCell(r, 1).font  = { color: { argb: 'CBD5E1' } };
    r++;

    const intrinsicRow = r;
    sheet.getCell(r, 1).value = isFCFE
        ? 'INTRINSIC EQUITY VALUE — FCFE (VND per share)'
        : 'Enterprise Value — FCFF (VND per share)';
    sheet.getCell(r, 1).font  = { bold: true, size: 12, color: { argb: ACCENT } };
    const intrinsicCell = sheet.getCell(r, 2);
    const intrinsicCached = isFCFE
        ? (valuationResults?.['valuations'] as Record<string, unknown>)?.['fcfe'] ?? detailsData?.['shareValue']
        : detailsData?.['enterprise_value_per_share'];
    intrinsicCell.value = {
        formula: applicable ? `=IF(AND(B${discRateRow}>0,B${sharesRow}>0,B${baseRow}>0),B${sumPVRow}+B${pvTvRefRow},0)` : '0',
        ...(intrinsicCached != null ? { result: applicable ? toNumber(intrinsicCached) : 0 } : {}),
    };
    intrinsicCell.numFmt = '#,##0';
    intrinsicCell.font   = { bold: true, size: 13, color: { argb: ACCENT } };
    intrinsicCell.fill   = { type: 'pattern', pattern: 'solid', fgColor: { argb: LIGHT_BG } };
    applyBorders(intrinsicCell, 'medium');
    r++;
    let equityValueRow = intrinsicRow;

    // FCFF is an enterprise-value model.  Reconcile it to equity value
    // before showing an investable per-share result.
    if (!isFCFE) {
        const netDebtRow = r;
        sheet.getCell(r, 1).value = 'Less: Net Debt / (Add: Net Cash) per Share';
        const netDebtCell = sheet.getCell(r, 2);
        const netDebtPerShare = toNumber(detailsData?.['net_debt_per_share'], 0);
        netDebtCell.value = netDebtPerShare;
        netDebtCell.numFmt = '#,##0';
        applyBorders(netDebtCell);
        r++;

        equityValueRow = r;
        sheet.getCell(r, 1).value = 'INTRINSIC EQUITY VALUE — FCFF (VND per share)';
        sheet.getCell(r, 1).font = { bold: true, size: 12, color: { argb: ACCENT } };
        const equityCell = sheet.getCell(r, 2);
        const equityCached = toNumber((valuationResults?.['valuations'] as Record<string, unknown>)?.['fcff'], 0);
        equityCell.value = equityCached > 0
            ? { formula: (applicable ? `=IF(B${baseRow}>0,MAX(0,B${intrinsicRow}-B${netDebtRow}),0)` : '0'), result: equityCached }
            : { formula: (applicable ? `=IF(B${baseRow}>0,MAX(0,B${intrinsicRow}-B${netDebtRow}),0)` : '0') };
        equityCell.numFmt = '#,##0';
        equityCell.font = { bold: true, size: 13, color: { argb: ACCENT } };
        equityCell.fill = { type: 'pattern', pattern: 'solid', fgColor: { argb: LIGHT_BG } };
        applyBorders(equityCell, 'medium');
        r++;
    }

    sheet.getCell(r, 1).value = 'Current Price (VND)';
    const cpCell = sheet.getCell(r, 2);
    cpCell.value  = { formula: `=Assumptions!B${I.currentPrice}` };
    cpCell.numFmt = '#,##0';
    applyBorders(cpCell);
    r++;

    sheet.getCell(r, 1).value = 'Upside / Downside';
    sheet.getCell(r, 1).font  = { bold: true };
    const upCell = sheet.getCell(r, 2);
    upCell.value  = { formula: `=IF(B${r-1}>0,(B${equityValueRow}-B${r-1})/B${r-1},0)` };
    upCell.numFmt = '+0.00%;-0.00%';
    upCell.font   = { bold: true };
    applyBorders(upCell, 'medium');

    sheet.getColumn(1).width = 42;
    sheet.getColumn(2).width = 24;
    sheet.getColumn(3).width = 28;
    sheet.getColumn(4).width = 16;
    sheet.getColumn(5).width = 24;
    sheet.getColumn(6).width = 24;
}


/**
 * Mirrors row counters in buildDCFSheet to find intrinsicRow without writing cells.
 * FCFF has two extra EV-to-equity bridge rows.
 */
export function computeDCFIntrinsicRow(_type: 'FCFE' | 'FCFF', years: number): number {
    let r = 5;
    r += 1;           // component header
    r += 5;           // 5 component rows
    r += 1;           // shares row
    r += 1;           // divider
    // baseRow = r; no increment
    r += 2;           // r+=2 after base row → step2 sectionHeader
    r += 1;           // after sectionHeader
    r += 1;           // discRateRow
    r += 1;           // growthHighRow
    r += 2;           // growthTermRow + blank → step3 sectionHeader
    r += 1;           // after sectionHeader
    r += 1;           // projection header row
    r += years;
    r += 1;           // blank before step4
    r += 1;           // after step4 sectionHeader
    r += 1;           // tvRow
    r += 1;           // tvGGRow
    r += 2;           // pvTvRow + blank
    r += 1;           // after step5 sectionHeader
    r += 1;           // sumPVRow
    r += 1;           // pvTvRefRow
    r += 1;           // divider
    // intrinsicRow = r; FCFF then adds net debt and equity-value rows.
    return _type === 'FCFF' ? r + 2 : r;
}
