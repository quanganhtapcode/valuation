import ExcelJS from 'exceljs';
import { I, type CoordRegistry } from '../layout';
import { BLUE, FONT, MUTED, TITLE_BAND, colLetter } from '../style';

const CONTENTS: [string, string][] = [
    ['Summary', 'Fair value by model, weights and verdict'],
    ['Assumptions', 'All model inputs: price, rates, growth, weights'],
    ['Income Statement', 'Five-year historical income statement'],
    ['Balance Sheet', 'Five-year historical balance sheet'],
    ['Cash Flow', 'Five-year historical cash flow statement'],
    ['Key Ratios', 'Margins, returns and leverage'],
    ['FCFE Model', 'Free cash flow to equity DCF'],
    ['FCFF Model', 'Free cash flow to firm DCF'],
    ['Comparables', 'Justified P/E and P/B'],
    ['Sensitivity', 'Model coverage and DCF sensitivity'],
    ['Sector Peers', 'Peer multiples used for the medians'],
    ['Forecast Drivers', 'Historical growth and forecast inputs'],
    ['Model Audit', 'Data sources and valuation policy'],
];

/** Cover: title, table of contents with links, and model checks (0 = OK). */
export function createCoverSheet(sheet: ExcelJS.Worksheet, symbol: string, coordReg: CoordRegistry) {
    const font = (size: number, extra: Partial<ExcelJS.Font> = {}): Partial<ExcelJS.Font> => ({ name: FONT, size, ...extra });
    [3, 22, 44, 4, 40, 12].forEach((w, i) => { sheet.getColumn(i + 1).width = w; });
    sheet.views = [{ showGridLines: false }];
    sheet.properties.defaultRowHeight = 16;

    for (let c = 1; c <= 6; c++) sheet.getCell(1, c).fill = { type: 'pattern', pattern: 'solid', fgColor: { argb: TITLE_BAND } };
    const band = sheet.getCell(1, 2);
    band.value = 'quanganh.org  |  Equity valuation model';
    band.font = font(12, { bold: true, color: { argb: 'FFFFFF' } });
    band.alignment = { vertical: 'middle' };
    sheet.getRow(1).height = 42;

    const title = sheet.getCell(3, 2);
    title.value = `${symbol} — Valuation Model`;
    title.font = font(20, { bold: true, color: { argb: '4472C4' } });
    sheet.getRow(3).height = 30;
    const name = sheet.getCell(4, 2);
    name.value = { formula: 'Assumptions!B6' };
    name.font = font(12, { color: { argb: '000000' } });
    const date = sheet.getCell(5, 2);
    date.value = `Prepared ${new Date().toLocaleDateString('vi-VN')}  ·  All values in VND unless stated`;
    date.font = font(9, { italic: true, color: { argb: MUTED } });

    const heading = (row: number, col: number, text: string) => {
        const c = sheet.getCell(row, col);
        c.value = text;
        c.font = font(14, { bold: true, color: { argb: TITLE_BAND } });
        for (const cc of col === 2 ? [2, 3] : [5, 6]) sheet.getCell(row, cc).border = { bottom: { style: 'thin', color: { argb: TITLE_BAND } } };
    };
    heading(7, 2, 'Table of Contents');
    heading(7, 5, 'Model Checks');

    CONTENTS.forEach(([target, text], i) => {
        const r = 9 + i;
        const link = sheet.getCell(r, 2);
        link.value = { text: target, hyperlink: `#'${target}'!A1`, tooltip: `Open ${target}` };
        link.font = font(11, { color: { argb: BLUE }, underline: true });
        const desc = sheet.getCell(r, 3);
        desc.value = text;
        desc.font = font(10, { color: { argb: '000000' } });
    });

    const checks: [string, string][] = [
        ['Model weights sum to 100%', `IF(ABS(Assumptions!B${I.wPS + 1}-100)<0.01,0,1)`],
        ['Market price available', `IF(Assumptions!B${I.currentPrice}>0,0,1)`],
        ['Terminal growth below cost of equity', `IF(Assumptions!B${I.growthTerminal}<Assumptions!B${I.ke},0,1)`],
    ];
    const bs = coordReg['Balance Sheet'];
    if (bs?.bsa53 && bs?.bsa96) {
        const a = `'Balance Sheet'!${colLetter(bs.bsa53.col)}${bs.bsa53.row}`;
        const b = `'Balance Sheet'!${colLetter(bs.bsa96.col)}${bs.bsa96.row}`;
        checks.push(['Balance sheet balances (latest year)', `IF(ABS(${a}-${b})<=MAX(1,ABS(${a})*0.001),0,1)`]);
    }
    const first = 9;
    checks.forEach(([label, formula], i) => {
        const r = first + i;
        const l = sheet.getCell(r, 5);
        l.value = label;
        l.font = font(10, { color: { argb: '000000' } });
        const v = sheet.getCell(r, 6);
        v.value = { formula };
        v.numFmt = '"OK";"ERROR";"OK"';
        v.font = font(10, { bold: true, color: { argb: '000000' } });
        v.alignment = { horizontal: 'right' };
    });
    const last = first + checks.length - 1;
    const total = last + 1;
    sheet.getCell(total, 5).value = 'All checks';
    sheet.getCell(total, 5).font = font(10, { bold: true });
    const tc = sheet.getCell(total, 6);
    tc.value = { formula: `IF(SUM(F${first}:F${last})=0,0,1)` };
    tc.numFmt = '"OK";"ERROR";"OK"';
    tc.font = font(10, { bold: true });
    tc.alignment = { horizontal: 'right' };
    tc.border = { top: { style: 'thin', color: { argb: '000000' } } };
    sheet.addConditionalFormatting({
        ref: `F${first}:F${total}`,
        rules: [
            { type: 'cellIs', operator: 'equal', formulae: [1], priority: 1, style: { font: { color: { argb: 'C00000' }, bold: true } } },
            { type: 'cellIs', operator: 'equal', formulae: [0], priority: 2, style: { font: { color: { argb: '00804A' }, bold: true } } },
        ],
    });

    const legendRow = total + 3;
    heading(legendRow, 5, 'Colour Code');
    const legend: [string, string][] = [
        ['1,234', 'Blue: hard-coded input or historical data'],
        ['1,234', 'Black: formula'],
    ];
    legend.forEach(([sample, text], i) => {
        const r = legendRow + 2 + i;
        const s = sheet.getCell(r, 6);
        s.value = sample;
        s.font = font(10, { color: { argb: i === 0 ? BLUE : '000000' } });
        s.alignment = { horizontal: 'right' };
        sheet.getCell(r, 5).value = text;
        sheet.getCell(r, 5).font = font(10);
    });

    const disclaimer = sheet.getCell(9 + CONTENTS.length + 2, 2);
    disclaimer.value = 'For information only, not investment advice. Data: VCI via quanganh.org.';
    disclaimer.font = font(9, { italic: true, color: { argb: MUTED } });
}
