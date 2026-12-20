import ExcelJS from 'exceljs';
import { I } from '../layout';
import { ACCENT, DARK, GREEN_BG, HEADER_BG, LIGHT_BG, applyBorders, colLetter, normalizePercentValue, sectionHeader, toNumber } from '../style';

// ═══════════════════════════════════════════════════════════════════════
// COMPARABLES SHEET (P/E section + P/B section on same sheet)
// ═══════════════════════════════════════════════════════════════════════
export function createComparablesSheet(sheet: ExcelJS.Worksheet, valuationResults: Record<string, unknown>) {
    sheet.mergeCells('A1:H1');
    const t = sheet.getCell('A1');
    t.value = 'COMPARABLE VALUATION — P/E & P/B ANALYSIS';
    t.font  = { bold: true, size: 15, color: { argb: 'FFFFFF' } };
    t.fill  = { type: 'pattern', pattern: 'solid', fgColor: { argb: DARK } };
    t.alignment = { horizontal: 'center', vertical: 'middle' };
    sheet.getRow(1).height = 30;

    sheet.mergeCells('A2:H2');
    sheet.getCell('A2').value = 'Fair Value = Metric × Multiple  |  All inputs reference Assumptions sheet';
    sheet.getCell('A2').font  = { italic: true, color: { argb: '64748B' }, size: 9 };
    sheet.getCell('A2').alignment = { horizontal: 'center' };

    // Section 1: P/E Analysis (rows 4–21)
    buildMultipleSectionOnSheet(sheet, 'PE', valuationResults, 4);

    // Section 2: P/B Analysis (rows 23–40)
    buildMultipleSectionOnSheet(sheet, 'PB', valuationResults, 23);

    sheet.getColumn(1).width = 26;
    for (let ci = 2; ci <= 8; ci++) sheet.getColumn(ci).width = 16;
}


export function buildMultipleSectionOnSheet(
    sheet: ExcelJS.Worksheet,
    type: 'PE' | 'PB',
    valuationResults: Record<string, unknown>,
    startRow: number
) {
    const isPE         = type === 'PE';
    const label        = isPE ? 'P/E' : 'P/B';
    const metricLabel  = isPE ? 'EPS Used for P/E (VND)' : 'BVPS (VND)';
    const baseMetricRow = isPE ? I.peEPS : I.bvps;
    const multipleRow  = isPE ? I.peMultiple : I.pbMultiple;

    let r = startRow;
    sectionHeader(sheet, r, `  ${label} ANALYSIS`, 8);
    r++;

    // Inputs
    sheet.getCell(r, 1).value = metricLabel;
    sheet.getCell(r, 1).font  = { bold: true };
    const metCell = sheet.getCell(r, 2);
    metCell.value  = { formula: `=Assumptions!B${baseMetricRow}` };
    metCell.numFmt = '#,##0';
    metCell.fill   = { type: 'pattern', pattern: 'solid', fgColor: { argb: LIGHT_BG } };
    applyBorders(metCell);
    const metricInputRow = r;
    r++;

    sheet.getCell(r, 1).value = `${label} Multiple Applied`;
    sheet.getCell(r, 1).font  = { bold: true };
    const multCell = sheet.getCell(r, 2);
    multCell.value  = { formula: `=Assumptions!B${multipleRow}` };
    multCell.numFmt = '0.00';
    multCell.fill   = { type: 'pattern', pattern: 'solid', fgColor: { argb: LIGHT_BG } };
    applyBorders(multCell, 'medium');
    sheet.getCell(r, 3).value = '← edit in Assumptions sheet';
    sheet.getCell(r, 3).font  = { italic: true, color: { argb: '64748B' }, size: 9 };
    const multipleInputRow = r;
    r++;

    // Fair Value
    sheet.getCell(r, 1).value = `FAIR VALUE — ${label} (VND/share)`;
    sheet.getCell(r, 1).font  = { bold: true, size: 11, color: { argb: ACCENT } };
    const fairCell = sheet.getCell(r, 2);
    const fairCached = isPE
        ? toNumber((valuationResults?.['valuations'] as Record<string, unknown>)?.['justified_pe'], 0)
        : toNumber((valuationResults?.['valuations'] as Record<string, unknown>)?.['justified_pb'], 0);
    fairCell.value  = fairCached > 0
        ? { formula: `=B${metricInputRow}*B${multipleInputRow}`, result: fairCached }
        : { formula: `=B${metricInputRow}*B${multipleInputRow}` };
    fairCell.numFmt = '#,##0';
    fairCell.font   = { bold: true, size: 12, color: { argb: ACCENT } };
    fairCell.fill   = { type: 'pattern', pattern: 'solid', fgColor: { argb: LIGHT_BG } };
    applyBorders(fairCell, 'medium');
    const fairRow = r;
    r++;

    sheet.getCell(r, 1).value = 'Current Market Price (VND)';
    const cpCell = sheet.getCell(r, 2);
    cpCell.value  = { formula: `=Assumptions!B${I.currentPrice}` };
    cpCell.numFmt = '#,##0';
    applyBorders(cpCell);
    r++;

    sheet.getCell(r, 1).value = 'Upside / Downside';
    sheet.getCell(r, 1).font  = { bold: true };
    const upCell = sheet.getCell(r, 2);
    upCell.value  = { formula: `=IF(B${r-1}>0,(B${fairRow}-B${r-1})/B${r-1},0)` };
    upCell.numFmt = '+0.00%;-0.00%';
    upCell.font   = { bold: true };
    applyBorders(upCell, 'medium');
    r += 2;

    // Sensitivity table (7 multiples × 5 metrics)
    sheet.getCell(r, 1).value = `${label} ↓ / Multiple →`;
    sheet.getCell(r, 1).font  = { bold: true };
    applyBorders(sheet.getCell(r, 1));

    const multipleOffsets = [-0.3, -0.2, -0.1, 0, 0.1, 0.2, 0.3];
    const metricOffsets   = [-0.2, -0.1, 0, 0.1, 0.2];

    multipleOffsets.forEach((mo, ci) => {
        const c = sheet.getCell(r, ci + 2);
        c.value  = { formula: `=B${multipleInputRow}*(1+${mo})` };
        c.numFmt = '0.00';
        c.font   = { bold: true };
        c.fill   = { type: 'pattern', pattern: 'solid', fgColor: { argb: HEADER_BG } };
        applyBorders(c);
    });
    r++;

    metricOffsets.forEach((mo) => {
        const lc = sheet.getCell(r, 1);
        lc.value  = { formula: `=B${metricInputRow}*(1+${mo})` };
        lc.numFmt = '#,##0';
        lc.font   = { bold: mo === 0 };
        lc.fill   = { type: 'pattern', pattern: 'solid', fgColor: { argb: mo === 0 ? LIGHT_BG : 'F8FAFC' } };
        applyBorders(lc);

        multipleOffsets.forEach((mmo, ci) => {
            const vc = sheet.getCell(r, ci + 2);
            vc.value  = { formula: `=B${metricInputRow}*(1+${mo})*B${multipleInputRow}*(1+${mmo})` };
            vc.numFmt = '#,##0';
            applyBorders(vc);
            if (mo === 0 && mmo === 0) {
                vc.fill = { type: 'pattern', pattern: 'solid', fgColor: { argb: GREEN_BG } };
                vc.font = { bold: true };
            }
        });
        r++;
    });
}


// Helper: computes the fair value row number for a multiple section in the Comparables sheet
export function comparablesFairRow(type: 'PE' | 'PB'): number {
    // PE starts at row 4: sectionHeader(4), r=5 (metric), r=6 (multiple), r=7 (fair value)
    if (type === 'PE') return 7;
    // PB starts at row 23: sectionHeader(23), r=24 (metric), r=25 (multiple), r=26 (fair value)
    return 26;
}


// ═══════════════════════════════════════════════════════════════════════
// SECTOR PEERS SHEET
// ═══════════════════════════════════════════════════════════════════════
export function createSectorPeersSheet(sheet: ExcelJS.Worksheet, valuationResults: Record<string, unknown>) {
    const sp          = (valuationResults.sector_peers ?? {}) as Record<string, unknown>;
    const comparables = ((valuationResults?.['export'] as Record<string, unknown>)?.['comparables'] ?? {}) as Record<string, unknown>;
    const detailedPeers: Record<string, unknown>[] = (comparables?.['peers_detailed'] as Record<string, unknown>[] ?? sp.peers_detail as Record<string, unknown>[] ?? []);
    let peers: Record<string, unknown>[] = detailedPeers;

    if (peers.length === 0) {
        const pePeers = Array.isArray(comparables?.['pe_ttm']
            ? (comparables['pe_ttm'] as Record<string, unknown>)?.['peers'] : [])
            ? (comparables['pe_ttm'] as Record<string, unknown>)?.['peers'] as Record<string, unknown>[]
            : [];
        const pbPeers = Array.isArray((comparables?.['pb'] as Record<string, unknown>)?.['peers'])
            ? (comparables['pb'] as Record<string, unknown>)['peers'] as Record<string, unknown>[]
            : [];
        const pbMap = new Map<string, number>(
            pbPeers.map(p => [String(p?.symbol ?? '').toUpperCase(), toNumber(p?.pb, 0)])
        );
        peers = pePeers.map(p => ({
            symbol:    String(p?.symbol ?? '').toUpperCase(),
            market_cap: null,
            pe_ratio:  toNumber(p?.pe, 0),
            pb_ratio:  pbMap.get(String(p?.symbol ?? '').toUpperCase()) ?? null,
            ps_ratio:  null,
            roe:       null,
            roa:       null,
            sector:    (comparables?.['industry'] as string) ?? (sp.sector as string) ?? '',
        }));
    }

    sheet.mergeCells('A1:I1');
    const titleCell = sheet.getCell('A1');
    titleCell.value = 'SECTOR PEERS COMPARISON';
    titleCell.font  = { bold: true, size: 15, color: { argb: 'FFFFFF' } };
    titleCell.fill  = { type: 'pattern', pattern: 'solid', fgColor: { argb: DARK } };
    titleCell.alignment = { horizontal: 'center', vertical: 'middle' };
    sheet.getRow(1).height = 30;

    let r = 3;
    sectionHeader(sheet, r, '  SECTOR SUMMARY', 9);
    r++;

    const summaryData: [string, ExcelJS.CellValue, string][] = [
        ['Sector',      ((comparables?.['industry'] as string) ?? (sp.sector as string) ?? 'N/A'), ''],
        ['Median P/E',  toNumber((comparables?.['pe_ttm'] as Record<string, unknown>)?.['used'] ?? sp.median_pe, 0), '0.00'],
        ['Median P/B',  toNumber((comparables?.['pb'] as Record<string, unknown>)?.['used'] ?? sp.median_pb, 0), '0.00'],
        ['Peers Count', peers.length, '0'],
    ];
    summaryData.forEach(([lbl, val, fmt]) => {
        sheet.getCell(r, 1).value = lbl;
        const vc  = sheet.getCell(r, 2);
        vc.value  = val;
        if (fmt) vc.numFmt = fmt;
        applyBorders(vc);
        r++;
    });
    r++;

    sectionHeader(sheet, r, '  PEER COMPANIES', 9);
    r++;

    ['#', 'Symbol', 'Market Cap (Bn VND)', 'P/E', 'P/B', 'P/S', 'ROE (%)', 'ROA (%)', 'Sector'].forEach((h, ci) => {
        const c = sheet.getCell(r, ci + 1);
        c.value = h;
        c.font  = { bold: true };
        c.fill  = { type: 'pattern', pattern: 'solid', fgColor: { argb: HEADER_BG } };
        c.alignment = { horizontal: 'center', wrapText: true };
        applyBorders(c);
    });
    sheet.getRow(r).height = 24;
    r++;

    if (peers.length === 0) {
        sheet.mergeCells(r, 1, r, 9);
        sheet.getCell(r, 1).value = 'No peer data available.';
        sheet.getCell(r, 1).font  = { italic: true, color: { argb: '64748B' } };
        sheet.getCell(r, 1).alignment = { horizontal: 'center' };
    } else {
        const dataStart = r;
        peers.forEach((p, idx) => {
            sheet.getCell(r, 1).value = idx + 1;
            sheet.getCell(r, 1).alignment = { horizontal: 'center' };
            applyBorders(sheet.getCell(r, 1));

            sheet.getCell(r, 2).value = String(p.symbol ?? '');
            sheet.getCell(r, 2).font  = { bold: true };
            applyBorders(sheet.getCell(r, 2));

            const mc = sheet.getCell(r, 3);
            mc.value  = toNumber(p.market_cap ?? p.marketCap, 0) / 1e9;
            mc.numFmt = '#,##0.0';
            applyBorders(mc);

            const pe = sheet.getCell(r, 4);
            pe.value  = toNumber(p.pe_ratio ?? p.pe, 0) > 0 ? toNumber(p.pe_ratio ?? p.pe) : null;
            pe.numFmt = '0.00';
            applyBorders(pe);

            const pb = sheet.getCell(r, 5);
            pb.value  = toNumber(p.pb_ratio ?? p.pb, 0) > 0 ? toNumber(p.pb_ratio ?? p.pb) : null;
            pb.numFmt = '0.00';
            applyBorders(pb);

            const ps = sheet.getCell(r, 6);
            ps.value  = toNumber(p.ps_ratio ?? p.ps, 0) > 0 ? toNumber(p.ps_ratio ?? p.ps) : null;
            ps.numFmt = '0.00';
            applyBorders(ps);

            const roe = sheet.getCell(r, 7);
            roe.value  = normalizePercentValue(p.roe ?? 0);
            roe.numFmt = '0.00%';
            applyBorders(roe);

            const roa = sheet.getCell(r, 8);
            roa.value  = normalizePercentValue(p.roa ?? 0);
            roa.numFmt = '0.00%';
            applyBorders(roa);

            sheet.getCell(r, 9).value = String(p.sector ?? '');
            applyBorders(sheet.getCell(r, 9));

            if (idx % 2 === 0) {
                for (let ci = 1; ci <= 9; ci++) {
                    sheet.getCell(r, ci).fill = { type: 'pattern', pattern: 'solid', fgColor: { argb: 'F8FAFC' } };
                }
            }
            r++;
        });

        const dataEnd = r - 1;
        r++;

        // Median row
        sheet.getCell(r, 1).value = 'MEDIAN';
        sheet.getCell(r, 1).font  = { bold: true };
        applyBorders(sheet.getCell(r, 1));

        ([4, 5, 6] as const).forEach(ci => {
            const colLet = colLetter(ci);
            const mc = sheet.getCell(r, ci);
            mc.value  = { formula: `=IFERROR(MEDIAN(${colLet}${dataStart}:${colLet}${dataEnd}),0)` };
            mc.numFmt = '0.00';
            mc.font   = { bold: true };
            mc.fill   = { type: 'pattern', pattern: 'solid', fgColor: { argb: LIGHT_BG } };
            applyBorders(mc, 'medium');
        });

        ([7, 8] as const).forEach(ci => {
            const colLet = colLetter(ci);
            const mc = sheet.getCell(r, ci);
            mc.value  = { formula: `=IFERROR(MEDIAN(${colLet}${dataStart}:${colLet}${dataEnd}),0)` };
            mc.numFmt = '0.00%';
            mc.font   = { bold: true };
            mc.fill   = { type: 'pattern', pattern: 'solid', fgColor: { argb: LIGHT_BG } };
            applyBorders(mc, 'medium');
        });
    }

    sheet.getColumn(1).width = 5;
    sheet.getColumn(2).width = 12;
    sheet.getColumn(3).width = 22;
    [4,5,6,7,8].forEach(ci => sheet.getColumn(ci).width = 10);
    sheet.getColumn(9).width = 22;
}
