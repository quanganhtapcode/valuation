import ExcelJS from 'exceljs';
import { DARK, HEADER_BG, LIGHT_BG, applyBorders, sectionHeader, toNumber } from '../style';

const STEPS = [-0.02, -0.01, 0, 0.01, 0.02];
const MODEL_NAMES: Record<string, string> = {
    fcfe: 'FCFE', fcff: 'FCFF', justified_pe: 'P/E', justified_pb: 'P/B', graham: 'Graham',
};

/** Per-share DCF with growth fading from g₁ toward gₙ, as on the platform. */
export function dcfPerShare(base: number, growth: number, rate: number, terminal: number, years: number): number {
    if (base <= 0 || rate <= 0 || years < 1) return 0;
    let g = terminal;
    if (g >= rate) g = Math.max(0, rate - 0.01);
    if (g < 0) g = 0;
    let cf = base;
    let pv = 0;
    for (let t = 1; t <= years; t++) {
        cf *= 1 + growth + (g - growth) * (t - 1) / years;
        pv += cf / (1 + rate) ** t;
    }
    return pv + (cf * (1 + g)) / (rate - g) / (1 + rate) ** years;
}

// ═══════════════════════════════════════════════════════════════════════
// SENSITIVITY SHEET — DCF value per share across discount rate and growth
// ═══════════════════════════════════════════════════════════════════════
export function createSensitivitySheet(
    sheet: ExcelJS.Worksheet,
    valuationResults: Record<string, unknown>,
    symbol: string,
    years: number,
) {
    sheet.mergeCells('A1:G1');
    const title = sheet.getCell('A1');
    title.value = `SENSITIVITY & MODEL COVERAGE — ${symbol}`;
    title.font = { bold: true, size: 15, color: { argb: 'FFFFFF' } };
    title.fill = { type: 'pattern', pattern: 'solid', fgColor: { argb: DARK } };
    title.alignment = { horizontal: 'center' };

    const diagnostics = (valuationResults.model_diagnostics ?? {}) as Record<string, { applicable?: boolean; available?: boolean; notes?: string[] }>;
    const coverage = (valuationResults.model_coverage ?? {}) as { models_used?: string[]; weight_share?: number; low?: boolean };

    // Model coverage: which models fed the blended value, and why others did not.
    sectionHeader(sheet, 3, '  MODEL COVERAGE', 7);
    ['Model', 'Status', 'Reason'].forEach((h, i) => {
        const c = sheet.getCell(4, i + 1);
        c.value = h; c.font = { bold: true };
        c.fill = { type: 'pattern', pattern: 'solid', fgColor: { argb: HEADER_BG } };
        applyBorders(c);
    });
    let r = 5;
    for (const [key, name] of Object.entries(MODEL_NAMES)) {
        const d = diagnostics[key] ?? {};
        const used = (coverage.models_used ?? []).includes(key);
        const status = used ? 'Used' : d.applicable === false ? 'Not applicable' : d.available === false ? 'No data' : 'Weight 0';
        const reason = (d.notes ?? []).join('; ');
        [name, status, reason].forEach((v, i) => { const c = sheet.getCell(r, i + 1); c.value = v; applyBorders(c); });
        r++;
    }
    sheet.getCell(r, 1).value = 'Share of intended weight with a value';
    sheet.getCell(r, 2).value = toNumber(coverage.weight_share, 0);
    sheet.getCell(r, 2).numFmt = '0%';
    if (coverage.low) {
        sheet.getCell(r, 3).value = 'Few models produced a value: treat the fair value as indicative.';
        sheet.getCell(r, 3).font = { color: { argb: 'B45309' }, italic: true };
    }
    r += 2;

    // Pick the DCF model that is applicable and produced a value.
    const pick = (['fcff', 'fcfe'] as const).find(k => diagnostics[k]?.available);
    sectionHeader(sheet, r, `  DCF SENSITIVITY (${pick ? pick.toUpperCase() : 'N/A'}) — VALUE PER SHARE, VND`, 7);
    r++;
    if (!pick) {
        sheet.getCell(r, 1).value = 'No cash-flow model is applicable or available for this company; see model coverage above.';
        sheet.getCell(r, 1).font = { italic: true, color: { argb: '64748B' } };
        return;
    }
    const details = (valuationResults[`${pick}_details`] ?? {}) as Record<string, unknown>;
    const base = toNumber(details.base_cashflow_per_share, 0);
    const rate = toNumber(details.discount_rate, 0);
    const growth = toNumber(details.annual_growth, 0);
    const terminal = toNumber(details.terminal_growth, 0.03);
    const netDebt = pick === 'fcff' ? toNumber(details.net_debt_per_share, 0) : 0;

    sheet.getCell(r, 1).value = `Snapshot at export: rows = ${pick === 'fcff' ? 'WACC' : 'Ke'}, columns = year-1 growth (g₁). Terminal growth ${(terminal * 100).toFixed(1)}%, ${years} years${pick === 'fcff' ? ', net debt deducted' : ''}.`;
    sheet.getCell(r, 1).font = { italic: true, color: { argb: '64748B' }, size: 9 };
    r++;

    const head = sheet.getCell(r, 1);
    head.value = `${pick === 'fcff' ? 'WACC' : 'Ke'} \\ g₁`;
    head.font = { bold: true };
    head.fill = { type: 'pattern', pattern: 'solid', fgColor: { argb: HEADER_BG } };
    applyBorders(head);
    STEPS.forEach((dg, i) => {
        const c = sheet.getCell(r, i + 2);
        c.value = growth + dg; c.numFmt = '0.0%'; c.font = { bold: true };
        c.fill = { type: 'pattern', pattern: 'solid', fgColor: { argb: HEADER_BG } };
        applyBorders(c);
    });
    r++;
    for (const dr of STEPS) {
        const rc = sheet.getCell(r, 1);
        rc.value = rate + dr; rc.numFmt = '0.0%'; rc.font = { bold: true };
        applyBorders(rc);
        STEPS.forEach((dg, i) => {
            const value = Math.max(0, dcfPerShare(base, growth + dg, rate + dr, terminal, years) - netDebt);
            const c = sheet.getCell(r, i + 2);
            c.value = Math.round(value); c.numFmt = '#,##0';
            if (dr === 0 && dg === 0) { c.font = { bold: true }; c.fill = { type: 'pattern', pattern: 'solid', fgColor: { argb: LIGHT_BG } }; }
            applyBorders(c);
        });
        r++;
    }

    sheet.getColumn(1).width = 34;
    for (let c = 2; c <= 7; c++) sheet.getColumn(c).width = 16;
    sheet.getColumn(3).width = 40;
}
