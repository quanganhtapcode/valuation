import ExcelJS from 'exceljs';
import { I } from './layout';

// ─── Color constants ─────────────────────────────────────────────────────────
export const DARK         = '00308C';
export const ACCENT       = '00308C';
export const LIGHT_BG     = 'EFF6FF';
export const HEADER_BG    = '00308C';
export const TOTAL_BG     = 'F1F5F9';
export const GRAND_TOTAL_BG = 'E2E8F0';
export const INPUT_YLW    = 'FEF9C3';
export const GREEN_BG     = 'DCFCE7';
// RED_BG kept for potential future use
// const RED_BG    = 'FEE2E2';

export const BORDER_THIN:   ExcelJS.Border = { style: 'thin',   color: { argb: 'CBD5E1' } };
export const BORDER_MEDIUM: ExcelJS.Border = { style: 'medium', color: { argb: '64748B' } };

// ─── Style helpers ────────────────────────────────────────────────────────────
export function applyBorders(cell: ExcelJS.Cell, type: 'thin' | 'medium' = 'thin') {
    const b = type === 'medium' ? BORDER_MEDIUM : BORDER_THIN;
    cell.border = { top: b, left: b, bottom: b, right: b };
}

export function sectionHeader(sheet: ExcelJS.Worksheet, row: number, text: string, cols = 5) {
    sheet.mergeCells(row, 1, row, cols);
    const c = sheet.getCell(row, 1);
    c.value = text;
    c.font = { bold: true, color: { argb: 'FFFFFF' }, size: 11 };
    c.fill = { type: 'pattern', pattern: 'solid', fgColor: { argb: ACCENT } };
    c.alignment = { horizontal: 'left', indent: 1, vertical: 'middle' };
    sheet.getRow(row).height = 20;
}

export function labelValue(sheet: ExcelJS.Worksheet, row: number, label: string, col = 1) {
    const c = sheet.getCell(row, col);
    c.value = label;
    c.font = { color: { argb: '334155' } };
    c.alignment = { horizontal: 'left', indent: 1 };
}

export function setNote(sheet: ExcelJS.Worksheet, row: number, note: string, col = 3) {
    const c = sheet.getCell(row, col);
    c.value = note;
    c.font = { italic: true, color: { argb: '64748B' }, size: 9 };
}

export function toNumber(value: unknown, fallback = 0): number {
    if (value == null || value === '') return fallback;
    const n = Number(value);
    return Number.isFinite(n) ? n : fallback;
}

export function normalizePercentValue(value: unknown): number {
    const n = toNumber(value, 0);
    if (n === 0) return 0;
    return Math.abs(n) > 1 ? n / 100 : n;
}

// Excel column letter helper (1-based)
export function colLetter(col: number): string {
    let letter = '';
    let n = col;
    while (n > 0) {
        const rem = (n - 1) % 26;
        letter = String.fromCharCode(65 + rem) + letter;
        n = Math.floor((n - 1) / 26);
    }
    return letter;
}

// ─── Types ────────────────────────────────────────────────────────────────────


/** Consistent financial-model typography, navigation and print layout. */
export function styleWorkbook(workbook: ExcelJS.Workbook) {
    const moneyFormat = '#,##0;[Red](#,##0);"—"';
    const decimalFormat = '#,##0.00;[Red](#,##0.00);"—"';
    workbook.views = [{ x: 0, y: 0, width: 16000, height: 10000, visibility: 'visible', activeTab: 0, firstSheet: 0 }];
    workbook.eachSheet(sheet => {
        const peers = sheet.name === 'Sector Peers';
        if (!peers) sheet.getColumn(1).width = Math.max(sheet.getColumn(1).width ?? 0, 50.83);
        // Notes occupy the remaining panel instead of spilling into adjacent columns.
        if (sheet.name === 'Assumptions') {
            for (const row of [5, 6, 17, 19, 20, 21, 22, 23, 25, 26, 27, 28, 29, 33, 34, 35, 36, 37, 43, 44, 45, 46, 47, 52]) {
                if (row === 5 || row === 6) sheet.mergeCells(row, 2, row, 5);
                else if (!sheet.getCell(row, 3).isMerged) sheet.mergeCells(row, 3, row, 5);
            }
            sheet.getColumn(3).width = 28;
            sheet.getColumn(4).width = 12;
            sheet.getColumn(5).width = 12;
        }
        if (sheet.name === 'FCFE Model' || sheet.name === 'FCFF Model') {
            sheet.eachRow(row => {
                const note = row.getCell(3);
                if (typeof note.value === 'string' && !note.isMerged && [4, 5, 6].every(col => row.getCell(col).value == null)) {
                    sheet.mergeCells(row.number, 3, row.number, 6);
                }
            });
        }
        sheet.properties.defaultRowHeight = 21;
        sheet.properties.tabColor = { argb: sheet.name.includes('Model') || sheet.name === 'Assumptions' ? '007F6D' : ACCENT };
        sheet.views = [{ state: 'frozen', xSplit: peers ? 2 : 1, ySplit: peers ? 10 : 4, showGridLines: false, zoomScale: 90 }];
        sheet.pageSetup = {
            orientation: 'landscape', paperSize: 9, fitToPage: true,
            fitToWidth: 1, fitToHeight: 0, horizontalCentered: true,
            margins: { left: 0.3, right: 0.3, top: 0.45, bottom: 0.45, header: 0.2, footer: 0.2 },
            printArea: `A1:${colLetter(sheet.columnCount)}${sheet.rowCount}`,
            printTitlesRow: peers ? '1:10' : '1:4',
        };
        sheet.headerFooter = { oddFooter: '&Lquanganh.org  |  Valuation model&C&A&RPage &P of &N' };
        const mergedWidths = new Map<string, number>();
        for (const range of sheet.model.merges) {
            const [start, end] = range.split(':');
            const first = sheet.getCell(start);
            const last = sheet.getCell(end ?? start);
            let width = 0;
            for (let col = Number(first.col); col <= Number(last.col); col++) width += sheet.getColumn(col).width ?? 12;
            mergedWidths.set(first.address, width);
        }
        sheet.eachRow(row => {
            let height = row.height ?? 21;
            row.eachCell(cell => {
                if (cell.isMerged && cell.master.address !== cell.address) return;
                const fill = cell.fill;
                const header = fill?.type === 'pattern' && fill.fgColor?.argb === HEADER_BG;
                const formula = cell.type === ExcelJS.ValueType.Formula;
                const input = fill?.type === 'pattern' && fill.fgColor?.argb === INPUT_YLW && !formula;
                const linked = formula && cell.formula.includes('!');
                cell.font = {
                    ...cell.font, name: 'Calibri', size: row.number === 1 ? 18 : (header ? 11 : (cell.font?.size ?? 11)),
                    ...(header ? { color: { argb: 'FFFFFF' }, bold: true } : input ? { color: { argb: '00308C' } } : linked ? { color: { argb: '007F6D' } } : {}),
                };
                cell.alignment = { ...cell.alignment, vertical: 'middle', wrapText: true };
                if (!header && cell.alignment.horizontal !== 'center' && (typeof cell.value === 'number' || formula)) cell.alignment = { ...cell.alignment, horizontal: 'right' };
                if (cell.numFmt === '#,##0') cell.numFmt = moneyFormat;
                if (cell.numFmt === '#,##0.00') cell.numFmt = decimalFormat;
                if (cell.numFmt === '+0.00%;-0.00%') cell.numFmt = '+0.00%;[Red](0.00%);"—"';
                if (cell.numFmt === '0.00%') cell.numFmt = '0.00%;[Red](0.00%);"—"';
                if (formula && cell.formula.startsWith('=')) cell.value = { formula: cell.formula.slice(1), result: cell.result };
                if (input) {
                    cell.protection = { locked: false };
                    cell.note = 'Editable model input. Linked valuation sheets recalculate when this value changes.';
                }
                if (typeof cell.value === 'string' || cell.type === ExcelJS.ValueType.Hyperlink) {
                    const width = mergedWidths.get(cell.address) ?? sheet.getColumn(Number(cell.col)).width ?? 12;
                    const lines = Math.max(1, Math.ceil(cell.text.length / Math.max(1, width - 3)));
                    height = Math.max(height, Math.min(72, lines * (cell.font.size ?? 11) * 1.4 + 6));
                }
            });
            row.height = row.number === 1 ? 38 : height;
        });
    });
    const assumptions = workbook.getWorksheet('Assumptions');
    assumptions?.addConditionalFormatting({
        ref: `B${I.wPS + 1}`,
        rules: [{ type: 'expression', formulae: [`B${I.wPS + 1}<>100`], priority: 1,
            style: { fill: { type: 'pattern', pattern: 'solid', fgColor: { argb: 'FEE2E2' } }, font: { color: { argb: 'B91C1C' }, bold: true } } }],
    });
    const summary = workbook.getWorksheet('Summary');
    summary?.addConditionalFormatting({
        ref: 'E16:E23',
        rules: [
            { type: 'cellIs', operator: 'greaterThan', formulae: [0], priority: 1, style: { font: { color: { argb: '047857' } } } },
            { type: 'cellIs', operator: 'lessThan', formulae: [0], priority: 2, style: { font: { color: { argb: 'B91C1C' } } } },
        ],
    });
}
