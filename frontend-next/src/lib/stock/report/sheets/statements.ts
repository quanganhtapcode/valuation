import ExcelJS from 'exceljs';
import { CF_ROWS, type CoordRegistry, type StatementRow } from '../layout';
import { DARK, GRAND_TOTAL_BG, GREEN_BG, HEADER_BG, TOTAL_BG, applyBorders, colLetter, toNumber } from '../style';

// ═══════════════════════════════════════════════════════════════════════
// FINANCIAL STATEMENT SHEET BUILDER (IS / BS)
// ═══════════════════════════════════════════════════════════════════════
export function createStatementsSheet(
    sheet: ExcelJS.Worksheet,
    rows: StatementRow[],
    data: Record<string, unknown>[],
    years: number[],
    title: string,
    symbol: string,
    coordReg: CoordRegistry
) {
    const numYears  = years.length;
    const totalCols = 1 + numYears + 1; // label + years + YoY growth

    // Row 1: title
    sheet.mergeCells(1, 1, 1, totalCols);
    const titleCell = sheet.getCell(1, 1);
    titleCell.value = `${title.toUpperCase()} — ${symbol}`;
    titleCell.font  = { bold: true, size: 14, color: { argb: 'FFFFFF' } };
    titleCell.fill  = { type: 'pattern', pattern: 'solid', fgColor: { argb: DARK } };
    titleCell.alignment = { horizontal: 'center', vertical: 'middle' };
    sheet.getRow(1).height = 28;

    // Row 2: unit note
    sheet.mergeCells(2, 1, 2, totalCols);
    const unitCell = sheet.getCell(2, 1);
    unitCell.value = 'Unit: Billion VND (Tỷ đồng)  |  Monetary values ÷ 1,000,000,000';
    unitCell.font  = { italic: true, color: { argb: '64748B' }, size: 9 };
    unitCell.alignment = { horizontal: 'center' };

    // Row 3: blank
    // Row 4: headers
    const HDR_ROW = 4;
    sheet.getCell(HDR_ROW, 1).value = 'Line Item';
    sheet.getCell(HDR_ROW, 1).font = { bold: true };
    sheet.getCell(HDR_ROW, 1).fill = { type: 'pattern', pattern: 'solid', fgColor: { argb: HEADER_BG } };
    applyBorders(sheet.getCell(HDR_ROW, 1));

    years.forEach((yr, i) => {
        const c = sheet.getCell(HDR_ROW, 2 + i);
        c.value = yr;
        c.font  = { bold: true };
        c.fill  = { type: 'pattern', pattern: 'solid', fgColor: { argb: HEADER_BG } };
        c.alignment = { horizontal: 'center' };
        applyBorders(c);
    });

    if (numYears >= 2) {
        const yoyC = sheet.getCell(HDR_ROW, 2 + numYears);
        yoyC.value = 'YoY Growth';
        yoyC.font  = { bold: true };
        yoyC.fill  = { type: 'pattern', pattern: 'solid', fgColor: { argb: HEADER_BG } };
        yoyC.alignment = { horizontal: 'center' };
        applyBorders(yoyC);
    }
    sheet.getRow(HDR_ROW).height = 18;

    // Build year→data map
    const dataByYear: Record<number, Record<string, unknown>> = {};
    data.forEach(row => {
        const yr = toNumber(row.year);
        if (yr > 0) dataByYear[yr] = row;
    });

    let rowNum = 5;
    const sheetName = title;
    if (!coordReg[sheetName]) coordReg[sheetName] = {};

    let lastComputedBlankInserted = false;

    rows.forEach(rowDef => {
        // Insert blank before first computed row (margins)
        if (rowDef.isComputed && !lastComputedBlankInserted) {
            rowNum++;
            lastComputedBlankInserted = true;
        }

        const labelC = sheet.getCell(rowNum, 1);
        labelC.value = rowDef.label;
        const indentLevel = rowDef.indent ?? 0;
        labelC.alignment = { horizontal: 'left', indent: indentLevel === 0 ? 1 : 2 };

        // Style label based on row type
        if (rowDef.isGrandTotal) {
            labelC.font = { bold: true };
            labelC.fill = { type: 'pattern', pattern: 'solid', fgColor: { argb: GRAND_TOTAL_BG } };
            applyBorders(labelC, 'medium');
        } else if (rowDef.isTotal) {
            labelC.font = { bold: true };
            labelC.fill = { type: 'pattern', pattern: 'solid', fgColor: { argb: TOTAL_BG } };
            applyBorders(labelC);
        } else if (rowDef.isComputed) {
            labelC.font = { italic: true, color: { argb: '475569' } };
            applyBorders(labelC);
        } else {
            applyBorders(labelC);
        }

        years.forEach((yr, i) => {
            const col = 2 + i;
            const c   = sheet.getCell(rowNum, col);
            const yrData = dataByYear[yr] ?? {};
            let rawVal = 0;

            if (rowDef.isComputed) {
                // Margin computations — use Excel formulas referencing same sheet
                const reg = coordReg[sheetName];
                if (rowDef.key === 'gross_margin' && reg['isa5'] && reg['isa1']) {
                    const gpCell  = `${colLetter(reg['isa5'].col)}${reg['isa5'].row}`;
                    const revCell = `${colLetter(reg['isa1'].col)}${reg['isa1'].row}`;
                    // Offset to the correct column
                    const gpC  = `${colLetter(col)}${reg['isa5'].row}`;
                    const revC = `${colLetter(col)}${reg['isa1'].row}`;
                    void gpCell; void revCell;
                    c.value = { formula: `=IF(${revC}<>0,${gpC}/${revC},0)` };
                    c.numFmt = '0.0%';
                } else if (rowDef.key === 'ebit_margin' && reg['isa11'] && reg['isa1']) {
                    const ebitC = `${colLetter(col)}${reg['isa11'].row}`;
                    const revC  = `${colLetter(col)}${reg['isa1'].row}`;
                    c.value = { formula: `=IF(${revC}<>0,${ebitC}/${revC},0)` };
                    c.numFmt = '0.0%';
                } else if (rowDef.key === 'net_margin' && reg['isa20'] && reg['isa1']) {
                    const niC  = `${colLetter(col)}${reg['isa20'].row}`;
                    const revC = `${colLetter(col)}${reg['isa1'].row}`;
                    c.value = { formula: `=IF(${revC}<>0,${niC}/${revC},0)` };
                    c.numFmt = '0.0%';
                } else {
                    c.value = 0;
                    c.numFmt = '0.0%';
                }
                c.font = { italic: true, color: { argb: '475569' } };
                applyBorders(c);
            } else {
                rawVal = toNumber(yrData[rowDef.key], 0);
                if (rowDef.isEPS) {
                    c.value = rawVal;
                    c.numFmt = '#,##0';
                } else {
                    c.value = rawVal / 1e9;
                    c.numFmt = '#,##0.0';
                }
                c.alignment = { horizontal: 'right' };
                if (rowDef.isGrandTotal) {
                    c.font = { bold: true };
                    c.fill = { type: 'pattern', pattern: 'solid', fgColor: { argb: GRAND_TOTAL_BG } };
                    applyBorders(c, 'medium');
                } else if (rowDef.isTotal) {
                    c.font = { bold: true };
                    c.fill = { type: 'pattern', pattern: 'solid', fgColor: { argb: TOTAL_BG } };
                    applyBorders(c);
                } else {
                    applyBorders(c);
                }
                // Register coord for non-computed rows
                coordReg[sheetName][rowDef.key] = { col, row: rowNum };
            }
        });

        // YoY growth column (last 2 years)
        if (numYears >= 2 && !rowDef.isComputed) {
            const prevCol = 2 + numYears - 2;
            const lastCol = 2 + numYears - 1;
            const yoyCol  = 2 + numYears;
            const prevC = `${colLetter(prevCol)}${rowNum}`;
            const lastC = `${colLetter(lastCol)}${rowNum}`;
            const gc    = sheet.getCell(rowNum, yoyCol);
            if (!rowDef.isEPS) {
                gc.value  = { formula: `=IF(${prevC}<>0,(${lastC}-${prevC})/ABS(${prevC}),0)` };
                gc.numFmt = '+0.0%;-0.0%';
                gc.font   = { color: { argb: '475569' } };
            }
            applyBorders(gc);
        }

        rowNum++;
    });

    // Column widths
    sheet.getColumn(1).width = 36;
    for (let i = 2; i <= 1 + numYears; i++) sheet.getColumn(i).width = 14;
    if (numYears >= 2) sheet.getColumn(2 + numYears).width = 14;
}


// ═══════════════════════════════════════════════════════════════════════
// CASH FLOW SHEET (separate builder to handle FCF computed row)
// ═══════════════════════════════════════════════════════════════════════
export function createCFSheet(
    sheet: ExcelJS.Worksheet,
    data: Record<string, unknown>[],
    years: number[],
    symbol: string,
    coordReg: CoordRegistry
) {
    const numYears  = years.length;
    const totalCols = 1 + numYears + 1;
    const sheetName = 'Cash Flow';
    if (!coordReg[sheetName]) coordReg[sheetName] = {};

    // Row 1 title
    sheet.mergeCells(1, 1, 1, totalCols);
    const titleCell = sheet.getCell(1, 1);
    titleCell.value = `CASH FLOW STATEMENT — ${symbol}`;
    titleCell.font  = { bold: true, size: 14, color: { argb: 'FFFFFF' } };
    titleCell.fill  = { type: 'pattern', pattern: 'solid', fgColor: { argb: DARK } };
    titleCell.alignment = { horizontal: 'center', vertical: 'middle' };
    sheet.getRow(1).height = 28;

    // Row 2 unit
    sheet.mergeCells(2, 1, 2, totalCols);
    const unitCell = sheet.getCell(2, 1);
    unitCell.value = 'Unit: Billion VND (Tỷ đồng)  |  Monetary values ÷ 1,000,000,000';
    unitCell.font  = { italic: true, color: { argb: '64748B' }, size: 9 };
    unitCell.alignment = { horizontal: 'center' };

    // Row 4 headers
    const HDR_ROW = 4;
    sheet.getCell(HDR_ROW, 1).value = 'Line Item';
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
    if (numYears >= 2) {
        const yoyC = sheet.getCell(HDR_ROW, 2 + numYears);
        yoyC.value = 'YoY Growth';
        yoyC.font  = { bold: true };
        yoyC.fill  = { type: 'pattern', pattern: 'solid', fgColor: { argb: HEADER_BG } };
        yoyC.alignment = { horizontal: 'center' };
        applyBorders(yoyC);
    }
    sheet.getRow(HDR_ROW).height = 18;

    const dataByYear: Record<number, Record<string, unknown>> = {};
    data.forEach(row => {
        const yr = toNumber(row.year);
        if (yr > 0) dataByYear[yr] = row;
    });

    let rowNum = 5;
    let fcfBlankInserted = false;

    CF_ROWS.forEach(rowDef => {
        if (rowDef.isFCF && !fcfBlankInserted) {
            rowNum++;
            fcfBlankInserted = true;
        }

        const labelC = sheet.getCell(rowNum, 1);
        labelC.value = rowDef.label;
        labelC.alignment = { horizontal: 'left', indent: rowDef.indent === 0 ? 1 : 2 };

        if (rowDef.isTotal || rowDef.isFCF) {
            labelC.font = { bold: true };
            labelC.fill = { type: 'pattern', pattern: 'solid', fgColor: { argb: rowDef.isFCF ? GREEN_BG : TOTAL_BG } };
            applyBorders(labelC, rowDef.isFCF ? 'medium' : 'thin');
        } else {
            applyBorders(labelC);
        }

        years.forEach((yr, i) => {
            const col    = 2 + i;
            const c      = sheet.getCell(rowNum, col);
            const yrData = dataByYear[yr] ?? {};

            if (rowDef.isFCF) {
                // FCF = cfa18 + cfa19 (CapEx is negative in source)
                const reg = coordReg[sheetName];
                if (reg['cfa18'] && reg['cfa19']) {
                    const opC  = `${colLetter(col)}${reg['cfa18'].row}`;
                    const cxC  = `${colLetter(col)}${reg['cfa19'].row}`;
                    c.value  = { formula: `=${opC}-ABS(${cxC})` };
                    c.numFmt = '#,##0.0';
                    c.font   = { bold: true };
                    c.fill   = { type: 'pattern', pattern: 'solid', fgColor: { argb: GREEN_BG } };
                    applyBorders(c, 'medium');
                }
                coordReg[sheetName]['fcf'] = { col, row: rowNum };
            } else {
                const rawVal = toNumber(yrData[rowDef.key], 0);
                c.value     = rawVal / 1e9;
                c.numFmt    = '#,##0.0';
                c.alignment = { horizontal: 'right' };
                if (rowDef.isTotal) {
                    c.font = { bold: true };
                    c.fill = { type: 'pattern', pattern: 'solid', fgColor: { argb: TOTAL_BG } };
                    applyBorders(c);
                } else {
                    applyBorders(c);
                }
                coordReg[sheetName][rowDef.key] = { col, row: rowNum };
            }
        });

        // YoY growth
        if (numYears >= 2 && !rowDef.isFCF) {
            const prevCol = 2 + numYears - 2;
            const lastCol = 2 + numYears - 1;
            const yoyCol  = 2 + numYears;
            const prevC = `${colLetter(prevCol)}${rowNum}`;
            const lastC = `${colLetter(lastCol)}${rowNum}`;
            const gc    = sheet.getCell(rowNum, yoyCol);
            gc.value  = { formula: `=IF(${prevC}<>0,(${lastC}-${prevC})/ABS(${prevC}),0)` };
            gc.numFmt = '+0.0%;-0.0%';
            gc.font   = { color: { argb: '475569' } };
            applyBorders(gc);
        }

        rowNum++;
    });

    sheet.getColumn(1).width = 36;
    for (let i = 2; i <= 1 + numYears; i++) sheet.getColumn(i).width = 14;
    if (numYears >= 2) sheet.getColumn(2 + numYears).width = 14;
}
