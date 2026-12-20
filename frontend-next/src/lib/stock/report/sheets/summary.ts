import ExcelJS from 'exceljs';
import { I } from '../layout';
import { comparablesFairRow } from '../sheets/comparables';
import type { DCFRows } from '../sheets/dcf';
import { ACCENT, DARK, HEADER_BG, LIGHT_BG, TOTAL_BG, applyBorders, sectionHeader, toNumber } from '../style';

export function createSummarySheet(
    sheet: ExcelJS.Worksheet,
    stockData: Record<string, unknown>,
    valuationResults: Record<string, unknown>,
    modelWeights: Record<string, unknown>,
    symbol: string,
    years: number,
    dcf: { fcfe: DCFRows; fcff: DCFRows },
) {
    sheet.mergeCells('A1:F1');
    const t = sheet.getCell('A1');
    t.value = `VALUATION SUMMARY — ${symbol}`;
    t.font  = { bold: true, size: 18, color: { argb: 'FFFFFF' } };
    t.fill  = { type: 'pattern', pattern: 'solid', fgColor: { argb: DARK } };
    t.alignment = { horizontal: 'center', vertical: 'middle' };
    sheet.getRow(1).height = 36;

    const now = new Date();
    sheet.mergeCells('A2:F2');
    sheet.getCell('A2').value =
        `Generated: ${now.toLocaleDateString('vi-VN')}  |  All values VND/share  |  Formulas reference Assumptions, FCFE Model, FCFF Model, Comparables`;
    sheet.getCell('A2').font  = { italic: true, color: { argb: '64748B' }, size: 9 };
    sheet.getCell('A2').alignment = { horizontal: 'center' };

    sectionHeader(sheet, 4, '  KEY MARKET DATA', 6);
    const links = [
        ['Assumptions', '01  Edit assumptions'], ['FCFE Model', '02  FCFE valuation'],
        ['FCFF Model', '03  FCFF valuation'], ['Comparables', '04  Comparable multiples'],
        ['Income Statement', '05  Financial statements'], ['Key Ratios', '06  Financial ratios'],
        ['Sector Peers', '07  Sector peers'], ['Model Audit', '08  Sources & policy'],
    ];
    links.forEach(([target, text], index) => {
        const row = 5 + index;
        sheet.mergeCells(row, 4, row, 6);
        const cell = sheet.getCell(row, 4);
        cell.value = { text, hyperlink: `#'${target}'!A1`, tooltip: `Open ${target}` };
        cell.font = { color: { argb: ACCENT }, underline: true, size: 10 };
        cell.fill = { type: 'pattern', pattern: 'solid', fgColor: { argb: LIGHT_BG } };
    });

    let r = 5;
    const mktRows: [string, string, string][] = [
        ['Current Market Price (VND)', `=Assumptions!B${I.currentPrice}`, '#,##0'],
        ['EPS TTM (VND)',               `=Assumptions!B${I.eps}`,          '#,##0'],
        ['BVPS (VND)',                  `=Assumptions!B${I.bvps}`,         '#,##0'],
        ['Trailing P/E',               `=Assumptions!B${I.pe}`,           '0.00'],
        ['Trailing P/B',               `=Assumptions!B${I.pb}`,           '0.00'],
        ['ROE (%)',                     `=Assumptions!B${I.roe}`,          '0.00%'],
        ['ROA (%)',                     `=Assumptions!B${I.roa}`,          '0.00%'],
        ['Market Cap (Bn VND)',         `=Assumptions!B${I.marketCap}`,    '#,##0.0'],
    ];
    mktRows.forEach(([lbl, fml, fmt]) => {
        sheet.getCell(r, 1).value = lbl;
        const vc  = sheet.getCell(r, 2);
        vc.value  = { formula: fml };
        vc.numFmt = fmt;
        applyBorders(vc);
        r++;
    });
    r++;

    sectionHeader(sheet, r, '  INTRINSIC VALUE BY MODEL', 6);
    r++;

    ['Valuation Model', 'Intrinsic Value (VND)', 'Weight (%)', 'Weighted Contribution (VND)', 'Upside / Downside'].forEach((h, ci) => {
        const c = sheet.getCell(r, ci + 1);
        c.value = h;
        c.font  = { bold: true };
        c.fill  = { type: 'pattern', pattern: 'solid', fgColor: { argb: HEADER_BG } };
        c.alignment = { horizontal: 'center', wrapText: true };
        applyBorders(c);
    });
    sheet.getRow(r).height = 30;
    r++;

    const fcfeIR = dcf.fcfe.value;
    const fcffIR = dcf.fcff.value;

    const snapshotCp = toNumber(
        ((valuationResults?.['export'] as Record<string, unknown>)?.['market'] as Record<string, unknown>)?.['current_price']
        ?? (valuationResults?.['inputs'] as Record<string, unknown>)?.['current_price']
        ?? stockData?.current_price ?? stockData?.price, 0
    );

    const vals = valuationResults?.['valuations'] as Record<string, unknown> ?? {};
    const wt   = modelWeights ?? {};

    const snapshotModels = [
        { name: 'FCFE (Free Cash Flow to Equity)', value: toNumber(vals.fcfe, 0),          weight: toNumber(wt.fcfe ?? wt.FCFE ?? 25, 0),            formulaRef: `='FCFE Model'!B${fcfeIR}` },
        { name: 'FCFF (Free Cash Flow to Firm)',   value: toNumber(vals.fcff, 0),          weight: toNumber(wt.fcff ?? wt.FCFF ?? 25, 0),            formulaRef: `='FCFF Model'!B${fcffIR}` },
        { name: 'P/E Comparable',                 value: toNumber(vals.justified_pe, 0),  weight: toNumber(wt.justified_pe ?? wt.pe ?? wt.PE ?? 20, 0), formulaRef: `=Comparables!B${comparablesFairRow('PE')}` },
        { name: 'P/B Comparable',                 value: toNumber(vals.justified_pb, 0),  weight: toNumber(wt.justified_pb ?? wt.pb ?? wt.PB ?? 20, 0), formulaRef: `=Comparables!B${comparablesFairRow('PB')}` },
        { name: 'Graham Formula',                 value: toNumber(vals.graham, 0),         weight: toNumber(wt.graham ?? wt.Graham ?? 10, 0),        formulaRef: `=Assumptions!B${I.grahamValue}` },
        { name: 'P/S Comparable',                 value: toNumber(vals.justified_ps, 0),  weight: toNumber(wt.justified_ps ?? wt.ps ?? wt.PS ?? 0, 0), formulaRef: `=Assumptions!B${I.revPerShare}*Assumptions!B${I.psMultiple}` },
    ];

    let totalWeight = 0;
    let weightedSum = 0;
    snapshotModels.forEach(m => {
        if (m.value > 0 && m.weight > 0) {
            weightedSum += m.value * m.weight;
            totalWeight += m.weight;
        }
    });
    const weightedAvg = totalWeight > 0 ? weightedSum / totalWeight : 0;
    const snapshotUpside = snapshotCp > 0 ? (weightedAvg - snapshotCp) / snapshotCp : 0;

    const modelsStart = r;
    const modelsEnd = r + snapshotModels.length - 1;
    const activeWeights = `SUMIF(B${modelsStart}:B${modelsEnd},">0",C${modelsStart}:C${modelsEnd})`;
    const weightRows = [I.wFCFE, I.wFCFF, I.wPE, I.wPB, I.wGraham, I.wPS];
    snapshotModels.forEach((m, idx) => {
        sheet.getCell(r, 1).value = m.name;

        const vc  = sheet.getCell(r, 2);
        vc.value  = { formula: m.formulaRef, result: m.value };
        if (m.value <= 0 && !['FCFE (Free Cash Flow to Equity)', 'FCFF (Free Cash Flow to Firm)', 'Graham Formula'].includes(m.name)) {
            vc.value = { formula: `IF(${m.formulaRef.slice(1)}>0,${m.formulaRef.slice(1)},0)`, result: 0 };
        }
        vc.numFmt = '#,##0';
        applyBorders(vc);

        const wc  = sheet.getCell(r, 3);
        wc.value  = { formula: `Assumptions!B${weightRows[idx]}`, result: m.weight };
        wc.numFmt = '0.00';
        wc.alignment = { horizontal: 'center' };
        applyBorders(wc);

        const cc  = sheet.getCell(r, 4);
        cc.value = { formula: `IF(AND(B${r}>0,C${r}>0),IFERROR(B${r}*C${r}/${activeWeights},0),0)` };
        cc.numFmt = '#,##0';
        applyBorders(cc);

        const uc  = sheet.getCell(r, 5);
        uc.value = { formula: `IF(AND(Assumptions!B${I.currentPrice}>0,B${r}>0),B${r}/Assumptions!B${I.currentPrice}-1,0)` };
        uc.numFmt = '+0.00%;-0.00%';
        applyBorders(uc);

        if (idx % 2 === 0) {
            [1,2,3,4,5].forEach(ci => {
                sheet.getCell(r, ci).fill = { type: 'pattern', pattern: 'solid', fgColor: { argb: 'F8FAFC' } };
            });
        }
        r++;
    });

    r++;
    sheet.getCell(r, 1).value = 'WEIGHTED AVERAGE INTRINSIC VALUE';
    sheet.getCell(r, 1).font  = { bold: true, size: 12, color: { argb: ACCENT } };

    const wavgCell = sheet.getCell(r, 2);
    wavgCell.value = { formula: `SUM(D${modelsStart}:D${modelsEnd})`, result: weightedAvg };
    const weightedAverageRow = r;
    wavgCell.numFmt = '#,##0';
    wavgCell.font   = { bold: true, size: 13, color: { argb: ACCENT } };
    wavgCell.fill   = { type: 'pattern', pattern: 'solid', fgColor: { argb: LIGHT_BG } };
    applyBorders(wavgCell, 'medium');

    const twCell = sheet.getCell(r, 3);
    twCell.value = { formula: activeWeights, result: totalWeight };
    twCell.numFmt = '0.00';
    twCell.font   = { bold: true };
    applyBorders(twCell, 'medium');

    const tuCell = sheet.getCell(r, 5);
    tuCell.value = { formula: `IF(Assumptions!B${I.currentPrice}>0,B${r}/Assumptions!B${I.currentPrice}-1,0)`, result: snapshotUpside };
    tuCell.numFmt = '+0.00%;-0.00%';
    tuCell.font   = { bold: true, size: 12 };
    applyBorders(tuCell, 'medium');
    r += 2;

    // Verdict
    sectionHeader(sheet, r, '  INVESTMENT VERDICT', 6);
    r++;

    sheet.getCell(r, 1).value = 'Current Price (VND)';
    const cpV = sheet.getCell(r, 2);
    cpV.value = { formula: `Assumptions!B${I.currentPrice}`, result: snapshotCp };
    cpV.numFmt = '#,##0';
    applyBorders(cpV);
    r++;

    sheet.getCell(r, 1).value = 'Weighted Model Fair Value (VND)';
    const fvV = sheet.getCell(r, 2);
    fvV.value = { formula: `B${weightedAverageRow}`, result: weightedAvg };
    fvV.numFmt = '#,##0';
    fvV.font   = { bold: true };
    applyBorders(fvV, 'medium');
    r++;

    sheet.getCell(r, 1).value = 'Margin of Safety (Discount to Fair Value)';
    const mosV = sheet.getCell(r, 2);
    mosV.value = { formula: `IF(B${weightedAverageRow}>0,1-Assumptions!B${I.currentPrice}/B${weightedAverageRow},0)` };
    mosV.numFmt = '+0.00%;-0.00%';
    mosV.font   = { bold: true };
    applyBorders(mosV, 'medium');
    r++;

    sheet.getCell(r, 1).value = 'Signal (Undervalued if Upside > 15%)';
    const sigV = sheet.getCell(r, 2);
    sigV.value = { formula: `IF(OR(Assumptions!B${I.currentPrice}<=0,B${weightedAverageRow}<=0),"N/A",IF(E${weightedAverageRow}>0.15,"BUY — Undervalued",IF(E${weightedAverageRow}<-0.15,"SELL / Overvalued","HOLD — Fair Value")))` };
    sheet.mergeCells(r, 2, r, 3);
    sigV.font   = { bold: true };
    applyBorders(sigV, 'medium');

    sheet.mergeCells('A32:F33');
    sheet.getCell('A32').value = 'MODEL GUIDE  |  Blue: hard-coded inputs and historical data (edit boxed cells in Assumptions). Black: formulas. Weights are normalized across models with positive values. All prices are VND/share; cash-flow inputs are billion VND.';
    sheet.getCell('A32').font = { size: 10, color: { argb: '475569' } };
    sheet.getCell('A32').fill = { type: 'pattern', pattern: 'solid', fgColor: { argb: TOTAL_BG } };
    sheet.getRow(32).height = 28;

    sheet.getColumn(1).width = 44;
    sheet.getColumn(2).width = 24;
    sheet.getColumn(3).width = 14;
    sheet.getColumn(4).width = 28;
    sheet.getColumn(5).width = 20;
}
