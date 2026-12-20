import ExcelJS from 'exceljs';
import { type CoordRegistry } from '../layout';
import { DARK, HEADER_BG, applyBorders, colLetter, sectionHeader } from '../style';

// ═══════════════════════════════════════════════════════════════════════
// KEY RATIOS SHEET
// ═══════════════════════════════════════════════════════════════════════
export function createKeyRatiosSheet(
    sheet: ExcelJS.Worksheet,
    years: number[],
    coordReg: CoordRegistry,
    symbol: string
) {
    const numYears  = years.length;
    const totalCols = 1 + numYears;
    const isReg  = coordReg['Income Statement'] ?? {};
    const bsReg  = coordReg['Balance Sheet']    ?? {};
    const cfReg  = coordReg['Cash Flow']        ?? {};

    // Title
    sheet.mergeCells(1, 1, 1, totalCols);
    const titleCell = sheet.getCell(1, 1);
    titleCell.value = `KEY FINANCIAL RATIOS — ${symbol}`;
    titleCell.font  = { bold: true, size: 14, color: { argb: 'FFFFFF' } };
    titleCell.fill  = { type: 'pattern', pattern: 'solid', fgColor: { argb: DARK } };
    titleCell.alignment = { horizontal: 'center', vertical: 'middle' };
    sheet.getRow(1).height = 28;

    sheet.mergeCells(2, 1, 2, totalCols);
    const noteCell = sheet.getCell(2, 1);
    noteCell.value = 'All ratios computed via Excel formulas referencing Income Statement, Balance Sheet, and Cash Flow sheets.';
    noteCell.font  = { italic: true, color: { argb: '64748B' }, size: 9 };
    noteCell.alignment = { horizontal: 'center' };

    // Headers row 4
    const HDR_ROW = 4;
    sheet.getCell(HDR_ROW, 1).value = 'Ratio';
    sheet.getCell(HDR_ROW, 1).font  = { bold: true };
    sheet.getCell(HDR_ROW, 1).fill  = { type: 'pattern', pattern: 'solid', fgColor: { argb: HEADER_BG } };
    applyBorders(sheet.getCell(HDR_ROW, 1));

    years.forEach((yr, i) => {
        const c = sheet.getCell(HDR_ROW, 2 + i);
        c.value = yr;
        c.font  = { bold: true };
        c.fill  = { type: 'pattern', pattern: 'solid', fgColor: { argb: HEADER_BG } };
        c.alignment = { horizontal: 'center' };
        applyBorders(c);
    });
    sheet.getRow(HDR_ROW).height = 18;

    const mkFml = (fml: string) => ({ formula: fml });

    // Helper: get cell ref for a field in a sheet at a given year index
    const ref = (reg: Record<string, { col: number; row: number }>, field: string, yearIdx: number): string => {
        const entry = reg[field];
        if (!entry) return '0';
        const col = 2 + yearIdx; // data cols start at 2
        return `${colLetter(col)}${entry.row}`;
    };

    interface RatioDef {
        label: string;
        fmt: string;
        section?: boolean;
        formula: (yi: number) => string;
    }

    const ratioRows: RatioDef[] = [
        { label: 'PROFITABILITY', fmt: '', section: true, formula: () => '' },
        {
            label: 'ROE (Return on Equity)',
            fmt: '0.0%',
            formula: (yi) => {
                const ni  = ref(isReg, 'isa20', yi);
                const eq  = ref(bsReg, 'bsa78', yi);
                return `IF('Balance Sheet'!${eq}<>0,'Income Statement'!${ni}/'Balance Sheet'!${eq},0)`;
            }
        },
        {
            label: 'ROA (Return on Assets)',
            fmt: '0.0%',
            formula: (yi) => {
                const ni = ref(isReg, 'isa20', yi);
                const ta = ref(bsReg, 'bsa53', yi);
                return `IF('Balance Sheet'!${ta}<>0,'Income Statement'!${ni}/'Balance Sheet'!${ta},0)`;
            }
        },
        {
            label: 'Gross Margin',
            fmt: '0.0%',
            formula: (yi) => {
                const gp  = ref(isReg, 'isa5', yi);
                const rev = ref(isReg, 'isa1', yi);
                return `IF('Income Statement'!${rev}<>0,'Income Statement'!${gp}/'Income Statement'!${rev},0)`;
            }
        },
        {
            label: 'EBIT Margin',
            fmt: '0.0%',
            formula: (yi) => {
                const eb  = ref(isReg, 'isa11', yi);
                const rev = ref(isReg, 'isa1', yi);
                return `IF('Income Statement'!${rev}<>0,'Income Statement'!${eb}/'Income Statement'!${rev},0)`;
            }
        },
        {
            label: 'Net Margin',
            fmt: '0.0%',
            formula: (yi) => {
                const ni  = ref(isReg, 'isa20', yi);
                const rev = ref(isReg, 'isa1', yi);
                return `IF('Income Statement'!${rev}<>0,'Income Statement'!${ni}/'Income Statement'!${rev},0)`;
            }
        },
        { label: 'LEVERAGE & LIQUIDITY', fmt: '', section: true, formula: () => '' },
        {
            label: 'Debt / Equity',
            fmt: '0.00x',
            formula: (yi) => {
                const tl = ref(bsReg, 'bsa54', yi);
                const eq = ref(bsReg, 'bsa78', yi);
                return `IF('Balance Sheet'!${eq}<>0,'Balance Sheet'!${tl}/'Balance Sheet'!${eq},0)`;
            }
        },
        {
            label: 'Current Ratio',
            fmt: '0.00x',
            formula: (yi) => {
                const ca = ref(bsReg, 'bsa1',  yi);
                const cl = ref(bsReg, 'bsa55', yi);
                return `IF('Balance Sheet'!${cl}<>0,'Balance Sheet'!${ca}/'Balance Sheet'!${cl},0)`;
            }
        },
        {
            label: 'Interest Coverage (x)',
            fmt: '0.00x',
            formula: (yi) => {
                const eb = ref(isReg, 'isa11', yi);
                const ie = ref(isReg, 'isa8',  yi);
                return `IF(ABS('Income Statement'!${ie})>0,'Income Statement'!${eb}/ABS('Income Statement'!${ie}),0)`;
            }
        },
        { label: 'PER-SHARE METRICS', fmt: '', section: true, formula: () => '' },
        {
            label: 'EPS (VND)',
            fmt: '#,##0',
            formula: (yi) => {
                const eps = ref(isReg, 'isa23', yi);
                return `'Income Statement'!${eps}`;
            }
        },
        {
            label: 'FCF (Bn VND)',
            fmt: '#,##0.0',
            formula: (yi) => {
                const fcfEntry = cfReg['fcf'];
                if (!fcfEntry) return '0';
                const fcfC = `${colLetter(2 + yi)}${fcfEntry.row}`;
                return `'Cash Flow'!${fcfC}`;
            }
        },
    ];

    let rowNum = 5;
    ratioRows.forEach(rd => {
        if (rd.section) {
            // Section divider row
            sectionHeader(sheet, rowNum, `  ${rd.label}`, totalCols);
            rowNum++;
            return;
        }

        const labelC = sheet.getCell(rowNum, 1);
        labelC.value = rd.label;
        labelC.alignment = { horizontal: 'left', indent: 1 };
        applyBorders(labelC);

        years.forEach((_yr, yi) => {
            const col = 2 + yi;
            const c   = sheet.getCell(rowNum, col);
            const fmlStr = rd.formula(yi);
            if (fmlStr && fmlStr !== '0') {
                c.value = mkFml(`=${fmlStr}`);
            } else {
                c.value = 0;
            }
            c.numFmt    = rd.fmt;
            c.alignment = { horizontal: 'right' };
            applyBorders(c);
        });

        rowNum++;
    });

    sheet.getColumn(1).width = 36;
    for (let i = 2; i <= 1 + numYears; i++) sheet.getColumn(i).width = 14;
}
