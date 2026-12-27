import type ExcelJS from 'exceljs';
import { evaluate, type Value } from './calc';

// Banking-model conventions: navy title band, light-blue section bands, inputs
// and source data in blue, formulas in black, a rule above totals, no gridlines.
export const FONT = 'Open Sans';
export const NAVY = '132E57';
export const BLUE = '3271D2';
export const MUTED = '7F7F7F';
const BAND = 'D9E5F7';
const FIELD = 'FFF9E5';

export const FORMATS = {
    money: '_(#,##0_);(#,##0);_("–"_);_(@_)',
    billion: '_(#,##0.0_);(#,##0.0);_("–"_);_(@_)',
    percent: '_(0.0%_);(0.0%);_("–"_);_(@_)',
    rate: '_(0.00%_);(0.00%);_("–"_);_(@_)',
    change: '+0.0%;-0.0%;0.0%',
    times: '_(0.00_);(0.00);_("–"_);_(@_)',
    factor: '0.0000',
    whole: '0',
    text: '@',
} as const;
export type Format = keyof typeof FORMATS;

/** A cell address that knows its sheet, so formulas only name other sheets. */
export interface Ref { sheet: string; cell: string }
export type Kind = 'input' | 'data' | 'calc' | 'total' | 'result';

const solid = (argb: string): ExcelJS.Fill => ({ type: 'pattern', pattern: 'solid', fgColor: { argb } });
const line = (style: ExcelJS.BorderStyle, argb = '000000'): Partial<ExcelJS.Border> => ({ style, color: { argb } });

export function letter(column: number): string {
    let text = '';
    for (let n = column; n > 0; n = Math.floor((n - 1) / 26)) text = String.fromCharCode(65 + (n - 1) % 26) + text;
    return text;
}

/** Writes one worksheet from top to bottom in the house style. */
export class Pad {
    row = 1;

    constructor(readonly sheet: ExcelJS.Worksheet, readonly columns: number, widths: number[]) {
        widths.forEach((width, i) => { sheet.getColumn(i + 1).width = width; });
        sheet.views = [{ showGridLines: false, state: 'frozen', ySplit: 1 }];
        sheet.pageSetup = {
            orientation: columns > 5 ? 'landscape' : 'portrait', paperSize: 9, fitToPage: true, fitToWidth: 1, fitToHeight: 0,
            margins: { left: 0.4, right: 0.4, top: 0.5, bottom: 0.5, header: 0.2, footer: 0.2 },
        };
        sheet.headerFooter = { oddFooter: '&L&8quanganh.org&C&8&A&R&8&P/&N' };
    }

    ref(row: number, column: number): Ref { return { sheet: this.sheet.name, cell: `${letter(column)}${row}` }; }

    /** Formula text with references; the sheet name is left out for cells on this sheet. */
    f = (parts: TemplateStringsArray, ...values: (Ref | number | string)[]): { formula: string } => ({
        formula: parts.reduce((text, part, i) => {
            const value = values[i - 1];
            const shown = typeof value !== 'object' ? String(value)
                : value.sheet === this.sheet.name ? value.cell : `'${value.sheet.replace(/'/g, "''")}'!${value.cell}`;
            return text + shown + part;
        }),
    });

    title(text: string, note?: string) {
        for (let c = 1; c <= this.columns; c++) this.sheet.getCell(1, c).fill = solid(NAVY);
        const cell = this.sheet.getCell(1, 1);
        cell.value = text;
        cell.font = { name: FONT, size: 15, bold: true, color: { argb: 'FFFFFF' } };
        cell.alignment = { vertical: 'middle', indent: 1 };
        this.sheet.getRow(1).height = 36;
        this.row = 2;
        if (note) this.note(note);
        this.row++;
    }

    section(text: string) {
        for (let c = 1; c <= this.columns; c++) this.sheet.getCell(this.row, c).fill = solid(BAND);
        const cell = this.sheet.getCell(this.row, 1);
        cell.value = text;
        cell.font = { name: FONT, size: 11, bold: true, color: { argb: BLUE } };
        cell.alignment = { vertical: 'middle' };
        this.sheet.getRow(this.row).height = 20;
        this.row++;
    }

    note(text: string, row = this.row++, column = 1) {
        const cell = this.sheet.getCell(row, column);
        cell.value = text;
        cell.font = { name: FONT, size: 9, italic: true, color: { argb: MUTED } };
        cell.alignment = { vertical: 'middle' };
    }

    heads(labels: (string | number)[], format?: string) {
        labels.forEach((label, i) => {
            const cell = this.sheet.getCell(this.row, i + 1);
            cell.value = label;
            if (format && typeof label === 'number') cell.numFmt = format;
            cell.font = { name: FONT, size: 10, bold: true };
            cell.border = { bottom: line('medium', BLUE) };
            cell.alignment = { horizontal: i === 0 ? 'left' : 'right', vertical: 'middle', wrapText: true };
        });
        this.row++;
    }

    label(text: string, kind: Kind = 'calc', row = this.row, column = 1) {
        const cell = this.sheet.getCell(row, column);
        cell.value = text;
        cell.font = { name: FONT, size: 10, bold: kind === 'total' || kind === 'result' };
        cell.alignment = { vertical: 'middle', wrapText: true };
    }

    set(row: number, column: number, value: ExcelJS.CellValue, format: Format = 'money', kind: Kind = 'calc'): Ref {
        const cell = this.sheet.getCell(row, column);
        const strong = kind === 'total' || kind === 'result';
        cell.value = value;
        cell.numFmt = FORMATS[format];
        cell.font = { name: FONT, size: 10, bold: strong, color: { argb: kind === 'input' || kind === 'data' ? BLUE : '000000' } };
        cell.alignment = { horizontal: 'right', vertical: 'middle' };
        if (kind === 'input') {
            const hair = line('hair');
            cell.fill = solid(FIELD);
            cell.border = { top: hair, bottom: hair, left: hair, right: hair };
        } else if (strong) cell.border = { top: line('thin'), ...(kind === 'result' ? { bottom: line('medium') } : {}) };
        return this.ref(row, column);
    }

    /** A label, one value in column B and an optional note after it. */
    entry(text: string, value: ExcelJS.CellValue, format: Format = 'money', kind: Kind = 'calc', note?: string): Ref {
        this.label(text, kind);
        const ref = this.set(this.row, 2, value, format, kind);
        if (note) this.note(note, this.row, 3);
        this.row++;
        return ref;
    }

    gap() { this.row++; }
}

type FormulaCell = { formula: string; result?: Value };
const isFormula = (value: unknown): value is FormulaCell => typeof value === 'object' && value !== null && 'formula' in value;

/** Stores the result of every formula in the workbook. */
export function fillResults(workbook: ExcelJS.Workbook) {
    const done = new Map<string, Value>();
    const valueAt = (sheet: string, cell: string): Value => {
        const key = `${sheet}!${cell}`;
        const known = done.get(key);
        if (known !== undefined) return known;
        const value = workbook.getWorksheet(sheet)?.getCell(cell).value ?? null;
        if (!isFormula(value)) {
            const plain = typeof value === 'number' || typeof value === 'string' || typeof value === 'boolean' ? value : null;
            done.set(key, plain);
            return plain;
        }
        done.set(key, null); // a circular reference reads as empty instead of looping
        const result = evaluate(value.formula, (other, from, to) => {
            const home = other ?? sheet;
            if (!to) return [valueAt(home, from)];
            const first = workbook.getWorksheet(home)!.getCell(from);
            const last = workbook.getWorksheet(home)!.getCell(to);
            const values: Value[] = [];
            for (let r = Number(first.row); r <= Number(last.row); r++) {
                for (let c = Number(first.col); c <= Number(last.col); c++) values.push(valueAt(home, `${letter(c)}${r}`));
            }
            return values;
        });
        done.set(key, result);
        return result;
    };
    workbook.eachSheet(sheet => sheet.eachRow(row => row.eachCell(cell => {
        const value = cell.value;
        if (!isFormula(value)) return;
        const result = valueAt(sheet.name, cell.address);
        cell.value = { formula: value.formula, result: result ?? undefined } as ExcelJS.CellValue;
    })));
}
