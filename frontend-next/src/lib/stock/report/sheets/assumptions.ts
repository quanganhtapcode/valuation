import ExcelJS from 'exceljs';
import { type HistoricalData, I } from '../layout';
import { DARK, INPUT_YLW, TOTAL_BG, applyBorders, labelValue, normalizePercentValue, sectionHeader, setNote, toNumber } from '../style';

// ═══════════════════════════════════════════════════════════════════════
// ASSUMPTIONS SHEET (replaces old Inputs sheet — yellow editable cells)
// ═══════════════════════════════════════════════════════════════════════
export function createAssumptionsSheet(
    sheet: ExcelJS.Worksheet,
    stockData: Record<string, unknown>,
    valuationResults: Record<string, unknown>,
    assumptions: Record<string, unknown>,
    modelWeights: Record<string, unknown>,
    symbol: string,
    cashflowRow: Record<string, unknown> | null,
    historical: HistoricalData,
    years: number
) {
    const set = (row: number, label: string, value: unknown, fmt?: string, note?: string) => {
        labelValue(sheet, row, label);
        const vc  = sheet.getCell(row, 2);
        vc.value  = (value ?? null) as ExcelJS.CellValue;
        if (fmt) vc.numFmt = fmt;
        applyBorders(vc, 'thin');
        if (note) setNote(sheet, row, note);
    };

    const inputFill: ExcelJS.Fill = { type: 'pattern', pattern: 'solid', fgColor: { argb: INPUT_YLW } };
    const setAssumption = (row: number, label: string, value: number, fmt: string, note?: string) => {
        set(row, label, value, fmt, note);
        sheet.getCell(row, 2).fill = inputFill;
    };

    sheet.mergeCells('A1:E1');
    const title = sheet.getCell('A1');
    title.value = `ASSUMPTIONS & INPUTS — ${symbol}`;
    title.font  = { bold: true, size: 16, color: { argb: 'FFFFFF' } };
    title.fill  = { type: 'pattern', pattern: 'solid', fgColor: { argb: DARK } };
    title.alignment = { horizontal: 'center', vertical: 'middle' };
    sheet.getRow(1).height = 32;

    sheet.mergeCells('A2:E2');
    sheet.getCell('A2').value = 'Yellow cells are editable assumptions. All model sheets reference this sheet via formulas.';
    sheet.getCell('A2').font  = { italic: true, color: { argb: '64748B' }, size: 9 };
    sheet.getCell('A2').alignment = { horizontal: 'center' };

    // ── Company Data ──────────────────────────────────────────────────
    sectionHeader(sheet, 4, '  COMPANY DATA', 5);
    set(5, 'Symbol',       symbol);
    set(6, 'Company Name', (stockData.companyName as string) ?? (stockData.company_name as string) ?? symbol);

    const exportMarket = ((valuationResults['export'] as Record<string, unknown> | undefined)?.['market'] as Record<string, unknown> | undefined);
    const cp = toNumber(
        exportMarket?.['current_price']
        ?? (valuationResults?.['inputs'] as Record<string, unknown>)?.['current_price']
        ?? stockData.current_price ?? stockData.price ?? stockData.close, 0
    );
    const eps = toNumber(
        (valuationResults?.['inputs'] as Record<string, unknown>)?.['eps_ttm']
        ?? stockData.eps_ttm ?? stockData.eps, 0
    );
    const bvps = toNumber(
        (valuationResults?.['inputs'] as Record<string, unknown>)?.['bvps']
        ?? stockData.bvps ?? stockData.book_value, 0
    );
    const peRatio = toNumber(stockData.pe_ratio ?? stockData.pe ?? stockData.PE, eps > 0 ? cp / eps : 0);
    const pbRatio = toNumber(stockData.pb_ratio ?? stockData.pb ?? stockData.PB, bvps > 0 ? cp / bvps : 0);
    const roePct = stockData.roe == null && stockData.ROE == null ? null : normalizePercentValue(stockData.roe ?? stockData.ROE);
    const roaPct = stockData.roa == null && stockData.ROA == null ? null : normalizePercentValue(stockData.roa ?? stockData.ROA);
    const capitalStructure = (valuationResults.inputs as Record<string, unknown> | undefined)?.capital_structure as Record<string, unknown> | undefined;
    const marketCapBn = toNumber(stockData.market_cap ?? stockData.marketCap ?? capitalStructure?.market_cap) / 1e9;
    const rawShares = toNumber(
        (valuationResults?.['inputs'] as Record<string, unknown>)?.['shares_outstanding']
        ?? stockData.shares_outstanding ?? stockData.shareOutstanding, 0
    );
    const sharesOutstanding = rawShares;

    set(I.currentPrice,      'Current Market Price (VND)',   cp,               '#,##0',   'Market price at export');
    set(I.eps,               'EPS TTM (VND)',                eps,              '#,##0',   'Trailing 12-month EPS');
    set(I.bvps,              'BVPS (VND)',                   bvps,             '#,##0',   'Latest quarterly BVPS');
    set(I.pe,                'P/E Ratio (trailing)',         peRatio,          '0.00');
    set(I.pb,                'P/B Ratio (trailing)',         pbRatio,          '0.00');
    set(I.roe,               'ROE (%)',                      roePct,           '0.00%');
    set(I.roa,               'ROA (%)',                      roaPct,           '0.00%');
    set(I.marketCap,         'Market Cap (Billion VND)',     marketCapBn,      '#,##0.0');
    set(I.sharesOutstanding, 'Shares Outstanding',           sharesOutstanding,'#,##0',   'Used for per-share DCF');

    // ── DCF Assumptions ───────────────────────────────────────────────
    sectionHeader(sheet, 16, '  DCF / GROWTH ASSUMPTIONS', 5);
    sheet.mergeCells('A17:E17');
    sheet.getCell('A17').value = 'Highlighted cells below are key assumptions — edit to recalculate all model sheets.';
    sheet.getCell('A17').font  = { italic: true, color: { argb: '92400E' }, size: 9 };

    const a = assumptions ?? {};
    const auditedDCF = (valuationResults.fcfe_details ?? {}) as Record<string, unknown>;
    const auditedFCFF = (valuationResults.fcff_details ?? {}) as Record<string, unknown>;
    const growthHigh = auditedDCF.annual_growth != null ? toNumber(auditedDCF.annual_growth) : a.revenueGrowth != null
        ? toNumber(a.revenueGrowth, 0) / 100
        : toNumber(a.growthRate ?? a.growth_rate ?? 0.08);
    const growthTerm = auditedDCF.terminal_growth != null ? toNumber(auditedDCF.terminal_growth) : a.terminalGrowth != null
        ? toNumber(a.terminalGrowth, 0) / 100
        : toNumber(a.terminalGrowthRate ?? a.terminal_growth_rate ?? 0.03);
    const ke = auditedDCF.discount_rate != null ? toNumber(auditedDCF.discount_rate) : a.requiredReturn != null
        ? toNumber(a.requiredReturn, 0) / 100
        : toNumber(a.ke ?? a.costOfEquity ?? a.discount_rate ?? 0.12);
    const wacc = auditedFCFF.discount_rate != null ? toNumber(auditedFCFF.discount_rate) : a.wacc != null
        ? toNumber(a.wacc, 0) / 100
        : (toNumber(a.WACC, 0) > 0 ? toNumber(a.WACC, 0) / 100 : ke);

    setAssumption(I.growthHigh,    'High-Growth Rate (g₁)',        growthHigh,    '0.00%', `Applied to Years 1–${years}`);
    setAssumption(I.growthTerminal,'Terminal Growth Rate (gₙ)',     growthTerm,    '0.00%', 'Gordon Growth, perpetuity');
    setAssumption(I.ke,            'Cost of Equity — Ke',          ke,            '0.00%', 'Discount rate for FCFE');
    setAssumption(I.wacc,          'WACC',                         wacc,          '0.00%', 'Discount rate for FCFF');
    setAssumption(I.dcfYears,      'Projection Years',             years,    '0',     'Matches the platform DCF horizon');

    // ── Comparable Multiples ──────────────────────────────────────────
    sectionHeader(sheet, 24, '  COMPARABLE VALUATION MULTIPLES', 5);

    const revPerShare = toNumber((valuationResults?.['inputs'] as Record<string, unknown>)?.['rev_per_share'], 0);
    const peUsed = toNumber(
        (((valuationResults?.['export'] as Record<string, unknown>)?.['calculation'] as Record<string, unknown>)?.['justified_pe'] as Record<string, unknown>)?.['pe_used']
        ?? (valuationResults?.['inputs'] as Record<string, unknown>)?.['industry_median_pe_ttm_used'], 0
    );
    const pbUsed = toNumber(
        (((valuationResults?.['export'] as Record<string, unknown>)?.['calculation'] as Record<string, unknown>)?.['justified_pb'] as Record<string, unknown>)?.['pb_used']
        ?? (valuationResults?.['inputs'] as Record<string, unknown>)?.['industry_median_pb_used'], 0
    );
    const psUsed = toNumber(
        (((valuationResults?.['export'] as Record<string, unknown>)?.['calculation'] as Record<string, unknown>)?.['justified_ps'] as Record<string, unknown>)?.['ps_used']
        ?? (valuationResults?.['inputs'] as Record<string, unknown>)?.['industry_median_ps_used'], 0
    );
    const peVal = toNumber((valuationResults?.['valuations'] as Record<string, unknown>)?.['justified_pe'], 0);
    const pbVal = toNumber((valuationResults?.['valuations'] as Record<string, unknown>)?.['justified_pb'], 0);
    const psVal = toNumber((valuationResults?.['valuations'] as Record<string, unknown>)?.['justified_ps'], 0);

    const peMultiple  = peUsed > 0 ? peUsed : ((peVal > 0 && eps > 0)       ? peVal / eps       : toNumber(a.peRatio, 15));
    const pbMultiple  = pbUsed > 0 ? pbUsed : ((pbVal > 0 && bvps > 0)      ? pbVal / bvps      : toNumber(a.pbRatio, 2));
    const psMultiple  = psUsed > 0 ? psUsed : ((psVal > 0 && revPerShare > 0) ? psVal / revPerShare : toNumber(a.psRatio, 3));

    const peCalculation = (((valuationResults.export as Record<string, unknown>)?.calculation as Record<string, unknown>)?.justified_pe ?? {}) as Record<string, unknown>;
    set(I.peEPS, 'EPS Used for P/E (VND)', toNumber(peCalculation.eps_metric_used, eps), '#,##0', String(peCalculation.eps_metric_label ?? 'EPS TTM'));
    set(I.revPerShare, 'Revenue / Share (VND)', revPerShare, '#,##0', 'Used by P/S valuation');
    setAssumption(I.peMultiple, 'P/E Multiple Used', peMultiple, '0.00', 'Formula: see multiple drivers below');
    setAssumption(I.pbMultiple, 'P/B Multiple Used', pbMultiple, '0.00', 'Formula: see multiple drivers below');
    setAssumption(I.psMultiple, 'P/S Multiple Used', psMultiple, '0.00', 'Justified or sector median');

    // ── FCFE Inputs (seeded from latest historical CF) ────────────────
    sectionHeader(sheet, 30, '  FCFE RAW INPUTS (from latest financial statements)', 5);
    sheet.mergeCells('A31:E31');
    sheet.getCell('A31').value = 'Base FCFE = Operating Cash Flow − CapEx + Net Borrowing (average of TTM and up to two prior fiscal years)';
    sheet.getCell('A31').font  = { italic: true, color: { argb: '475569' }, size: 9 };

    // The backend valuation uses TTM cash-flow components.  Use the exact
    // audited inputs returned by that calculation so workbook formulas and
    // the platform result reconcile; statements remain available on their
    // own sheets for due diligence and presentation.
    const calculation = ((valuationResults?.['export'] as Record<string, unknown>)?.['calculation'] ?? {}) as Record<string, Record<string, unknown>>;
    const fcfeCalc = calculation['dcf_fcfe'] ?? {};
    const fcffCalc = calculation['dcf_fcff'] ?? {};

    // Use latest year from historical only as a fallback when a legacy API
    // response does not include calculation detail.
    const latestCF    = historical.cashflow.length > 0
        ? historical.cashflow[historical.cashflow.length - 1]
        : (cashflowRow ?? {});
    const fcfeNetIncome = toNumber(fcfeCalc['operating_cf'], toNumber(latestCF['cfa18'], 0));
    const fcfeDepr      = 0;
    const fcfeCapex     = toNumber(fcffCalc['capex_net'], Math.abs(toNumber(latestCF['cfa19'], 0)));
    const fcfeNB        = toNumber(fcfeCalc['net_borrowing'], toNumber(latestCF['cfa29'], 0) + toNumber(latestCF['cfa30'], 0));
    const basePeriods = Array.isArray(fcfeCalc['base_periods']) ? (fcfeCalc['base_periods'] as unknown[]).length : 0;
    const cfaPeriodLabel = fcfeCalc['operating_cf'] != null ? (basePeriods > 1 ? `Average of ${basePeriods} periods (TTM + prior years)` : 'Valuation cash-flow inputs (TTM)') : latestCF['year'] ? `Year ${latestCF['year']}` : 'Latest available report';

    set(I.fcfe_netIncome,     'Operating Cash Flow / CFO (Bn VND)',     fcfeNetIncome / 1e9, '#,##0.00', cfaPeriodLabel);
    set(I.fcfe_depreciation,  'Additional D&A adjustment (Bn VND)',     fcfeDepr / 1e9,      '#,##0.00', 'Already included in CFO');
    set(I.fcfe_workingCapital,'Additional ΔWorking Capital (Bn VND)',    0,                   '#,##0.00', 'Already included in CFO');
    set(I.fcfe_capex,         'Capital Expenditure / CapEx (Bn VND)',    fcfeCapex / 1e9,     '#,##0.00');
    set(I.fcfe_netBorrowing,  'Net Borrowing (Bn VND)',                  fcfeNB / 1e9,        '#,##0.00');

    // ── FCFF Inputs ───────────────────────────────────────────────────
    sectionHeader(sheet, 40, '  FCFF RAW INPUTS (from latest financial statements)', 5);
    sheet.mergeCells('A41:E41');
    sheet.getCell('A41').value = 'Base FCFF = Operating Cash Flow − CapEx + Interest × (1 − Tax)';
    sheet.getCell('A41').font  = { italic: true, color: { argb: '475569' }, size: 9 };

    const fcffInterestAT   = toNumber(fcffCalc['interest_after_tax'], 0);

    set(I.fcff_netIncome,      'Operating Cash Flow / CFO (Bn VND)',   fcfeNetIncome / 1e9,  '#,##0.00');
    set(I.fcff_interestAfterTax,'Interest × (1 − Tax) (Bn VND)',       fcffInterestAT / 1e9, '#,##0.00');
    set(I.fcff_depreciation,   'Additional D&A adjustment (Bn VND)',   0,                    '#,##0.00', 'Already included in CFO');
    set(I.fcff_workingCapital, 'Additional ΔWorking Capital (Bn VND)',  0,                    '#,##0.00', 'Already included in CFO');
    set(I.fcff_capex,          'Capital Expenditure / CapEx (Bn VND)',  fcfeCapex / 1e9,      '#,##0.00');

    // ── Graham ────────────────────────────────────────────────────────
    sectionHeader(sheet, 49, '  GRAHAM FORMULA VALUE', 5);
    sheet.getCell('A50').value = 'Graham Intrinsic Value = √( 22.5 × EPS × BVPS )';
    sheet.getCell('A50').font  = { italic: true, color: { argb: '475569' }, size: 9 };
    const grahamVal = toNumber((valuationResults?.['valuations'] as Record<string, unknown>)?.['graham'], 0);
    set(I.grahamValue, 'Graham Value (VND)', grahamVal, '#,##0', 'Recalculates from EPS TTM and BVPS');
    sheet.getCell(I.grahamValue, 2).value = {
        formula: `IF(AND(B${I.eps}>0,B${I.bvps}>0),SQRT(22.5*B${I.eps}*B${I.bvps}),0)`,
        result: grahamVal,
    };

    // ── Model Weights ─────────────────────────────────────────────────
    sectionHeader(sheet, 53, '  MODEL WEIGHTS (%)', 5);
    sheet.mergeCells('A54:E54');
    sheet.getCell('A54').value = 'Weights must sum to 100. Used in Summary weighted average formula.';
    sheet.getCell('A54').font  = { italic: true, color: { argb: '92400E' }, size: 9 };

    const wt = modelWeights ?? {};
    setAssumption(I.wFCFE,  'FCFE Weight (%)',   toNumber(wt.fcfe  ?? wt.FCFE  ?? 25), '0.00');
    setAssumption(I.wFCFF,  'FCFF Weight (%)',   toNumber(wt.fcff  ?? wt.FCFF  ?? 25), '0.00');
    setAssumption(I.wPE,    'P/E Weight (%)',    toNumber(wt.justified_pe ?? wt.pe ?? wt.PE ?? 20), '0.00');
    setAssumption(I.wPB,    'P/B Weight (%)',    toNumber(wt.justified_pb ?? wt.pb ?? wt.PB ?? 20), '0.00');
    setAssumption(I.wGraham,'Graham Weight (%)', toNumber(wt.graham ?? wt.Graham ?? 10), '0.00');
    setAssumption(I.wPS,    'P/S Weight (%)',    toNumber(wt.justified_ps ?? wt.ps ?? wt.PS ?? 0), '0.00');

    for (const row of [I.wFCFE, I.wFCFF, I.wPE, I.wPB, I.wGraham, I.wPS]) {
        sheet.getCell(row, 2).dataValidation = { type: 'decimal', operator: 'between', formulae: [0, 100], showErrorMessage: true, error: 'Enter a weight from 0 to 100.' };
    }
    sheet.getCell(I.dcfYears, 2).fill = { type: 'pattern', pattern: 'solid', fgColor: { argb: TOTAL_BG } };
    setNote(sheet, I.dcfYears, 'Set projection years on the platform, then export again.');
    const sumRow = I.wPS + 1;
    sheet.getCell(sumRow, 1).value = 'Sum of Weights (must = 100)';
    sheet.getCell(sumRow, 1).font  = { bold: true };
    sheet.getCell(sumRow, 2).value = {
        formula: `=B${I.wFCFE}+B${I.wFCFF}+B${I.wPE}+B${I.wPB}+B${I.wGraham}+B${I.wPS}`
    };
    sheet.getCell(sumRow, 2).numFmt = '0.00';
    sheet.getCell(sumRow, 2).font   = { bold: true };
    applyBorders(sheet.getCell(sumRow, 2), 'medium');

    // ── Multiple drivers ──────────────────────────────────────────────
    // P/E and P/B multiples are rebuilt from Ke, growth and ROE exactly as
    // the platform does, so editing those assumptions moves every model.
    sectionHeader(sheet, 65, '  P/E AND P/B MULTIPLE DRIVERS', 5);
    const peCalc = (calculation['justified_pe'] ?? {}) as Record<string, unknown>;
    const pbCalc = (calculation['justified_pb'] ?? {}) as Record<string, unknown>;
    const roeUsed = toNumber(peCalc.roe_used_pct, 0) / 100;
    set(I.peerPE, 'Peer Median P/E (ICB)', toNumber(peCalc.peer_median_pe, 0), '0.00', 'Size-band median shrunk toward full cohort');
    set(I.peerPB, 'Peer Median P/B (ICB)', toNumber(pbCalc.peer_median_pb, 0), '0.00', 'Size-band median shrunk toward full cohort');
    setAssumption(I.roeUsed, 'ROE Used', roeUsed, '0.00%', String(peCalc.roe_source ?? 'ROE'));
    set(I.stableGrowth, 'Stable Growth (after projection)', toNumber(peCalc.stable_growth, growthTerm), '0.00%', 'MIN(gₙ, Ke − 1%)');
    sheet.getCell(I.stableGrowth, 2).value = {
        formula: `MIN(B${I.growthTerminal},MAX(0,B${I.ke}-0.01))`, result: toNumber(peCalc.stable_growth, growthTerm),
    };
    set(I.fundPEOn, 'Use ROE-justified P/E (1 = yes)', peCalc.fundamental_applies ? 1 : 0, '0', 'Technology, general and utility companies');
    set(I.fundPBOn, 'Use ROE-justified P/B (1 = yes)', pbCalc.fundamental_applies ? 1 : 0, '0', 'Banks, brokers, insurers and funds');

    // Two-stage forward P/E: payout = 1 − g/ROE in each stage; growth g₁ for
    // N years, then the stable rate. Capped at 40×, as on the platform.
    const R = `B${I.roeUsed}`, K = `B${I.ke}`, G = `B${I.growthHigh}`, S = `B${I.stableGrowth}`, N = `B${I.dcfYears}`;
    const x = `((1+${G})/(1+${K}))`;
    const stage1 = `MAX(0,MIN(1,1-${G}/${R}))/(1+${K})*IF(ABS(${x}-1)<1E-9,${N},(1-${x}^${N})/(1-${x}))`;
    const stage2 = `MAX(0,MIN(1,1-${S}/${R}))*(1+${G})^(${N}-1)*(1+${S})/((${K}-${S})*(1+${K})^${N})`;
    set(I.fundPE, 'ROE-justified P/E (two-stage)', toNumber(peCalc.fundamental_pe, 0), '0.00');
    sheet.getCell(I.fundPE, 2).value = {
        formula: `IF(AND(B${I.fundPEOn}=1,${R}>0,${R}>MAX(${G},${S}),${K}>${S}),MAX(0,MIN(40,${stage1}+${stage2})),0)`,
        result: toNumber(peCalc.fundamental_pe, 0),
    };
    set(I.fundPB, 'ROE-justified P/B = (ROE − g)/(Ke − g)', toNumber(pbCalc.fundamental_pb, 0), '0.00');
    sheet.getCell(I.fundPB, 2).value = {
        formula: `IF(AND(B${I.fundPBOn}=1,${R}>${S},${K}>${S}),MAX(0,MIN(8,(${R}-${S})/(${K}-${S}))),0)`,
        result: toNumber(pbCalc.fundamental_pb, 0),
    };
    // 60% fundamental + 40% peer when both exist, else whichever exists.
    sheet.getCell(I.peMultiple, 2).value = {
        formula: `IF(B${I.fundPE}>0,IF(B${I.peerPE}>0,0.6*B${I.fundPE}+0.4*B${I.peerPE},B${I.fundPE}),B${I.peerPE})`,
        result: peMultiple,
    };
    sheet.getCell(I.pbMultiple, 2).value = {
        formula: `IF(B${I.fundPB}>0,IF(B${I.peerPB}>0,0.6*B${I.fundPB}+0.4*B${I.peerPB},B${I.fundPB}),B${I.peerPB})`,
        result: pbMultiple,
    };

    sheet.getColumn(1).width = 44;
    sheet.getColumn(2).width = 22;
    sheet.getColumn(3).width = 36;
}
