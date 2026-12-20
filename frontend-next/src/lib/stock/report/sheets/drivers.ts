import ExcelJS from 'exceljs';
import { type HistoricalData, I } from '../layout';
import { DARK, HEADER_BG, INPUT_YLW, applyBorders, colLetter, sectionHeader, toNumber } from '../style';

// ═══════════════════════════════════════════════════════════════════════
// SUMMARY SHEET
// ═══════════════════════════════════════════════════════════════════════
export function createForecastDriversSheet(
    sheet: ExcelJS.Worksheet,
    historical: HistoricalData,
    valuationResults: Record<string, unknown>,
    symbol: string,
 years: number,
) {
    const lastColumn = years + 2;
    sheet.mergeCells(1, 1, 1, lastColumn);
    const title = sheet.getCell('A1');
    title.value = `FORECAST DRIVERS — ${symbol}`;
    title.font = { bold: true, size: 16, color: { argb: 'FFFFFF' } };
    title.fill = { type: 'pattern', pattern: 'solid', fgColor: { argb: DARK } };
    title.alignment = { horizontal: 'center' };

    sheet.mergeCells(2, 1, 2, lastColumn);
    sheet.getCell('A2').value = 'Illustrative operating forecast. DCF models use the cash-flow inputs and growth rate on Assumptions.';
    sheet.getCell('A2').font = { italic: true, color: { argb: '64748B' }, size: 9 };

    const latestIncome = historical.income[historical.income.length - 1] ?? {};
    const latestCF = historical.cashflow[historical.cashflow.length - 1] ?? {};
    const latestRevenue = toNumber(latestIncome.isa1, 0);
    const latestEbit = toNumber(latestIncome.isa11, 0);
    const latestCapex = Math.abs(toNumber(latestCF.cfa19, 0));
    const inputGrowth = toNumber((valuationResults.inputs as Record<string, unknown> | undefined)?.growth_used, 8) / 100;
    const baseMargin = latestRevenue > 0 ? latestEbit / latestRevenue : 0;
    const baseCapexRatio = latestRevenue > 0 ? latestCapex / latestRevenue : 0;

    sectionHeader(sheet, 4, '  OPERATING DRIVERS', lastColumn);
    ['Driver', 'Historical', ...Array.from({ length: years }, (_, i) => `Year ${i + 1}`)].forEach((h, i) => {
        const c = sheet.getCell(5, i + 1); c.value = h; c.font = { bold: true }; c.fill = { type: 'pattern', pattern: 'solid', fgColor: { argb: HEADER_BG } }; applyBorders(c);
    });
    const drivers: Array<[string, number, string]> = [
        ['Revenue (VND)', latestRevenue, '#,##0'],
        ['Revenue growth', 0, '0.00%'],
        ['EBIT margin', baseMargin, '0.00%'],
        ['Capex / Revenue', baseCapexRatio, '0.00%'],
    ];
    drivers.forEach(([label, historicalValue, format], index) => {
        const r = 6 + index;
        sheet.getCell(r, 1).value = label;
        sheet.getCell(r, 2).value = historicalValue;
        sheet.getCell(r, 2).numFmt = format;
        for (let c = 3; c <= lastColumn; c++) {
            const cell = sheet.getCell(r, c);
            if (index === 0) cell.value = { formula: c === 3 ? `=B6*(1+C7)` : `=${colLetter(c - 1)}6*(1+${colLetter(c)}7)` };
            if (index === 1) cell.value = { formula: `Assumptions!B${I.growthHigh}`, result: inputGrowth };
            if (index === 2) cell.value = baseMargin;
            if (index === 3) cell.value = baseCapexRatio;
            cell.numFmt = format;
            if (index >= 2) cell.fill = { type: 'pattern', pattern: 'solid', fgColor: { argb: INPUT_YLW } };
            applyBorders(cell);
        }
    });
    sheet.mergeCells(12, 1, 12, lastColumn);
    sheet.getCell('A12').value = 'Revenue follows Assumptions growth. Yellow margin and CapEx ratio cells affect this illustrative schedule only.';
    sheet.getCell('A12').font = { italic: true, color: { argb: '64748B' }, size: 9 };
    sheet.getColumn(1).width = 30;
    for (let c = 2; c <= lastColumn; c++) sheet.getColumn(c).width = 16;
}


export function createModelAuditSheet(sheet: ExcelJS.Worksheet, valuationResults: Record<string, unknown>, symbol: string) {
    sheet.mergeCells('A1:C1');
    const title = sheet.getCell('A1');
    title.value = `MODEL POLICY & AUDIT TRAIL — ${symbol}`;
    title.font = { bold: true, size: 16, color: { argb: 'FFFFFF' } };
    title.fill = { type: 'pattern', pattern: 'solid', fgColor: { argb: DARK } };
    title.alignment = { horizontal: 'center' };
    const inputs = (valuationResults.inputs ?? {}) as Record<string, unknown>;
    const policy = (inputs.valuation_policy ?? {}) as Record<string, unknown>;
    const exportData = (valuationResults.export ?? {}) as Record<string, unknown>;
    const comparables = (exportData.comparables ?? {}) as Record<string, unknown>;
    sectionHeader(sheet, 4, '  VALUATION POLICY', 3);
    const rows: Array<[string, unknown, string]> = [
        ['Policy version', policy.version, 'Valuation-engine rules'],
        ['ICB archetype', policy.archetype, 'Determines primary valuation methods'],
        ['ICB-relative size bucket', policy.icb_size_bucket, 'Relative standing inside the ICB cohort'],
        ['Market-cap tier', policy.market_cap_tier, 'Market-wide context only; not used as a hard peer filter'],
        ['ICB rank', policy.icb_rank, 'Ranked by market cap inside ICB cohort'],
        ['ICB market-cap percentile', policy.icb_market_cap_percentile, 'Leadership is a peer-selection signal, not an automatic premium'],
        ['Peer cohort used', comparables.peer_cohort_used, 'Same ICB, using a relative market-cap range when sample is viable'],
        ['Comparable source', comparables.source, 'Source of P/E and P/B'],
        ['Cash-flow source', ((exportData.inputs_sources ?? {}) as Record<string, unknown>).cashflow_components, 'Base DCF input'],
        ['Balance-sheet source', ((exportData.inputs_sources ?? {}) as Record<string, unknown>).balance_sheet_components, 'Net debt / cash bridge'],
    ];
    rows.forEach(([label, value, note], i) => {
        const r = 5 + i;
        sheet.getCell(r, 1).value = label;
        sheet.getCell(r, 2).value = value as ExcelJS.CellValue;
        sheet.getCell(r, 3).value = note;
        applyBorders(sheet.getCell(r, 1)); applyBorders(sheet.getCell(r, 2)); applyBorders(sheet.getCell(r, 3));
    });
    sectionHeader(sheet, 16, '  MODEL WEIGHTS', 3);
    const weights = (inputs.model_weights ?? {}) as Record<string, unknown>;
    Object.entries(weights).forEach(([model, weight], i) => {
        sheet.getCell(17 + i, 1).value = model;
        sheet.getCell(17 + i, 2).value = Number(weight) / 100;
        sheet.getCell(17 + i, 2).numFmt = '0.0%';
        sheet.getCell(17 + i, 3).value = 'Policy weight; can be overridden by the user';
    });
    sheet.getColumn(1).width = 32; sheet.getColumn(2).width = 26; sheet.getColumn(3).width = 55;
}
