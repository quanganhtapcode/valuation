import ExcelJS from 'exceljs';
import { I } from './layout';
import { parts } from './merge';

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


// ─── Financial-model house style ─────────────────────────────────────────────
// Banking-model conventions: navy title band, light-blue section bands, year
// headers underlined in blue, hard-coded numbers in blue and formulas in black,
// accounting number formats, a rule above totals and no gridlines.
export const FONT        = 'Open Sans';
export const TITLE_BAND  = '132E57';
export const SECTION_BG  = 'D9E5F7';
export const BLUE        = '3271D2';
export const MUTED       = '7F7F7F';

const NUM_FORMATS: Record<string, string> = {
    '#,##0':          '_(#,##0_);(#,##0);_("–"_);_(@_)',
    '#,##0.0':        '_(#,##0.0_);(#,##0.0);_("–"_);_(@_)',
    '#,##0.00':       '_(#,##0.00_);(#,##0.00);_("–"_);_(@_)',
    '0.00':           '_(0.00_);(0.00);_("–"_);_(@_)',
    '0.0%':           '_(0.0%_);(0.0%);_("–"_);_(@_)',
    '0.00%':          '_(0.00%_);(0.00%);_("–"_);_(@_)',
    '+0.00%;-0.00%':  '_(+0.00%_);(0.00%);_("–"_);_(@_)',
};

const solid = (argb: string): ExcelJS.Fill => ({ type: 'pattern', pattern: 'solid', fgColor: { argb } });
const fillOf = (cell: ExcelJS.Cell) => (cell.fill?.type === 'pattern' && cell.fill.pattern === 'solid' ? cell.fill.fgColor?.argb : undefined);
const HAIR: ExcelJS.Border = { style: 'hair', color: { argb: '000000' } };
const THIN: ExcelJS.Border = { style: 'thin', color: { argb: '000000' } };
const MEDIUM: ExcelJS.Border = { style: 'medium', color: { argb: '000000' } };
const BLUE_RULE: ExcelJS.Border = { style: 'medium', color: { argb: BLUE } };

/** Section band in the house style (light blue, blue bold text). */
export function band(sheet: ExcelJS.Worksheet, row: number, text: string, cols: number, size = 12) {
    for (let c = 1; c <= cols; c++) sheet.getCell(row, c).fill = solid(SECTION_BG);
    const cell = sheet.getCell(row, 1);
    cell.value = text;
    cell.font = { name: FONT, size, bold: true, color: { argb: BLUE } };
    cell.alignment = { horizontal: 'left', vertical: 'middle' };
    sheet.getRow(row).height = size + 8;
}

/** Sub-section heading inside a part: bold navy text, no fill. */
function subheading(sheet: ExcelJS.Worksheet, row: number, text: string, cols: number) {
    for (let c = 1; c <= cols; c++) {
        const cell = sheet.getCell(row, c);
        cell.fill = { type: 'pattern', pattern: 'none' };
        cell.border = {};
    }
    const cell = sheet.getCell(row, 1);
    cell.value = text;
    cell.font = { name: FONT, size: 10, bold: true, color: { argb: TITLE_BAND } };
    cell.alignment = { horizontal: 'left', vertical: 'middle' };
    sheet.getRow(row).height = 18;
}

/** Restyles every sheet into the house style after the builders run. */
export function styleWorkbook(workbook: ExcelJS.Workbook) {
    workbook.views = [{ x: 0, y: 0, width: 16000, height: 10000, visibility: 'visible', activeTab: 0, firstSheet: 0 }];
    workbook.eachSheet(sheet => {
        if (sheet.name === 'Cover') return;
        const peers = sheet.name === 'Sector Peers';
        if (!peers) sheet.getColumn(1).width = Math.max(sheet.getColumn(1).width ?? 0, 46);
        if (sheet.name === 'Assumptions') {
            for (const row of [5, 6, 17, 19, 20, 21, 22, 23, 25, 26, 27, 28, 29, 33, 34, 35, 36, 37, 43, 44, 45, 46, 47, 52]) {
                if (row === 5 || row === 6) sheet.mergeCells(row, 2, row, 5);
                else if (!sheet.getCell(row, 3).isMerged) sheet.mergeCells(row, 3, row, 5);
            }
            sheet.getColumn(3).width = 28;
            sheet.getColumn(4).width = 12;
            sheet.getColumn(5).width = 12;
        }
        const lastCol = Math.max(6, sheet.columnCount);
        const meta = parts.get(sheet);
        // Section bands are full-width merges starting in column A below the title.
        const sectionRows = new Set<number>();
        for (const range of sheet.model.merges) {
            const [start, end] = range.split(':');
            const first = sheet.getCell(start);
            const last = sheet.getCell(end ?? start);
            if (Number(first.row) > 1 && Number(first.col) === 1 && Number(last.col) >= 3 && fillOf(first) === HEADER_BG) sectionRows.add(Number(first.row));
        }
        sheet.properties.defaultRowHeight = 15;
        sheet.views = [{ showGridLines: false }];
        sheet.pageSetup = {
            orientation: 'landscape', paperSize: 9, fitToPage: true,
            fitToWidth: 1, fitToHeight: 0, horizontalCentered: true,
            margins: { left: 0.3, right: 0.3, top: 0.45, bottom: 0.45, header: 0.2, footer: 0.2 },
            printArea: `A1:${colLetter(lastCol)}${sheet.rowCount}`,
            printTitlesRow: '1:2',
        };
        sheet.headerFooter = { oddFooter: '&L&8quanganh.org  |  Valuation model&C&8&A&R&8Page &P of &N' };
        const mergedWidths = new Map<string, number>();
        for (const range of sheet.model.merges) {
            const [start, end] = range.split(':');
            const first = sheet.getCell(start);
            const last = sheet.getCell(end ?? start);
            let width = 0;
            for (let col = Number(first.col); col <= Number(last.col); col++) width += sheet.getColumn(col).width ?? 12;
            mergedWidths.set(first.address, width);
        }
        sheet.eachRow({ includeEmpty: true }, row => {
            const r = row.number;
            if (r === 1) {
                for (let c = 1; c <= lastCol; c++) sheet.getCell(1, c).fill = solid(TITLE_BAND);
                const title = sheet.getCell(1, 1);
                title.font = { name: FONT, size: 16, bold: true, color: { argb: 'FFFFFF' } };
                title.alignment = { horizontal: 'left', vertical: 'middle', indent: 1 };
                row.height = 42;
                return;
            }
            if (meta?.titles.has(r)) {
                const text = String(sheet.getCell(r, 1).value ?? '').trim();
                band(sheet, r, text, lastCol, 13);
                for (let c = 1; c <= lastCol; c++) sheet.getCell(r, c).border = {};
                return;
            }
            if (sectionRows.has(r)) {
                const text = String(sheet.getCell(r, 1).value ?? '').trim();
                if (meta) subheading(sheet, r, text, lastCol);
                else band(sheet, r, text, lastCol);
                for (let c = 1; c <= lastCol && !meta; c++) sheet.getCell(r, c).border = {};
                return;
            }
            const noteRow = r === 2 || !!meta?.notes.has(r);
            let height = 15;
            row.eachCell({ includeEmpty: true }, cell => {
                if (cell.isMerged && cell.master.address !== cell.address) {
                    cell.border = {};
                    cell.fill = { type: 'pattern', pattern: 'none' };
                    return;
                }
                const fill = fillOf(cell);
                const formula = cell.type === ExcelJS.ValueType.Formula;
                const number = typeof cell.value === 'number';
                const header = fill === HEADER_BG;
                const input = fill === INPUT_YLW;
                const total = fill === TOTAL_BG;
                const grand = fill === GRAND_TOTAL_BG;
                const hyperlink = cell.type === ExcelJS.ValueType.Hyperlink;
                const { color, ...rest } = cell.font ?? {};
                delete rest.name;
                delete rest.size;
                const muted = !header && (rest.italic || color?.argb === '64748B' || color?.argb === '475569' || color?.argb === 'CBD5E1');
                cell.fill = { type: 'pattern', pattern: 'none' };
                cell.border = {};
                let fontColor = '000000';
                if (header) fontColor = '000000';
                else if (hyperlink) fontColor = BLUE;
                else if (input || (number && !muted)) fontColor = BLUE;
                else if (muted) fontColor = MUTED;
                cell.font = {
                    ...rest, name: FONT, size: noteRow || muted ? 9 : 10,
                    ...(header || total || grand ? { bold: true } : {}),
                    ...(noteRow ? { italic: true } : {}),
                    color: { argb: fontColor },
                };
                if (header) {
                    cell.border = { bottom: BLUE_RULE };
                    if (number && (!cell.numFmt || cell.numFmt === 'General') && cell.value as number > 1990 && cell.value as number < 2100) cell.numFmt = '0"A"';
                    cell.alignment = { ...cell.alignment, horizontal: Number(cell.col) === 1 || cell.alignment?.horizontal === 'left' ? 'left' : 'right' };
                }
                if (input) cell.border = { top: HAIR, bottom: HAIR, left: HAIR, right: HAIR };
                if ((total || grand) && Number(cell.col) > 1 && (number || formula)) cell.border = grand ? { top: THIN, bottom: MEDIUM } : { top: THIN };
                const mapped = NUM_FORMATS[cell.numFmt ?? ''];
                if (mapped) cell.numFmt = mapped;
                if (noteRow) cell.alignment = { horizontal: 'left' };
                cell.alignment = { ...cell.alignment, vertical: 'middle', wrapText: !noteRow && typeof cell.value === 'string' };
                if (!header && cell.alignment.horizontal !== 'center' && (number || formula)) cell.alignment = { ...cell.alignment, horizontal: 'right' };
                if (formula && cell.formula.startsWith('=')) cell.value = { formula: cell.formula.slice(1), result: cell.result };
                if (input) {
                    cell.protection = { locked: false };
                    cell.note = 'Input (blue). Linked valuation sheets recalculate when this value changes.';
                }
                if (typeof cell.value === 'string' || hyperlink) {
                    const width = mergedWidths.get(cell.address) ?? sheet.getColumn(Number(cell.col)).width ?? 12;
                    let lines = Math.max(1, Math.ceil(cell.text.length / Math.max(1, width - 3)));
                    if (header || noteRow) lines = 1;
                    height = Math.max(height, Math.min(72, lines * 14 + 2));
                }
            });
            row.height = height;
        });
    });
    const assumptions = workbook.getWorksheet('Assumptions');
    assumptions?.addConditionalFormatting({
        ref: `B${I.wPS + 1}`,
        rules: [{ type: 'expression', formulae: [`B${I.wPS + 1}<>100`], priority: 1,
            style: { fill: { type: 'pattern', pattern: 'solid', fgColor: { argb: 'FEE2E2' } }, font: { color: { argb: 'B91C1C' }, bold: true } } }],
    });
}
