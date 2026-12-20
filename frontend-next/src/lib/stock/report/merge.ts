import ExcelJS from 'exceljs';

/**
 * Stacks builder sheets into a few long sheets, like a banking model's
 * Cover / Outputs / Inputs / Model layout. Builders keep writing to their own
 * sheet from row 1; this moves the cells down and rewrites every formula and
 * hyperlink that points at a moved cell.
 */

interface Target { sheet: string; offset: number }
type RefMap = Record<string, Target>;

/** Rows to style as part titles and part notes, per final sheet. */
export const parts = new WeakMap<ExcelJS.Worksheet, { titles: Set<number>; notes: Set<number> }>();

const GAP = 2;

const unquote = (name: string) => (name.startsWith("'") ? name.slice(1, -1).replace(/''/g, "'") : name);
const quote = (name: string) => (/^[A-Za-z_][A-Za-z0-9_.]*$/.test(name) ? name : `'${name.replace(/'/g, "''")}'`);

// Optional sheet qualifier, a cell, and an optional range end.
const REF = /(?<![A-Za-z0-9_$.!'])(?:('(?:[^']|'')+'|[A-Za-z_][A-Za-z0-9_.]*)!)?(\$?[A-Z]{1,3}\$?)(\d+)(?::(\$?[A-Z]{1,3}\$?)(\d+))?(?![A-Za-z0-9_(!])/g;

/** Rewrites references in a formula written on sheet `own`, which ends up on sheet `home`. */
export function rewrite(formula: string, own: string, home: string, map: RefMap): string {
    return formula.split(/("(?:[^"]|"")*")/).map((part, i) => (i % 2 ? part : part.replace(REF, (all, q, c1, r1, c2, r2) => {
        const name = q ? unquote(q) : own;
        const target = map[name];
        if (!target) return all;
        const end = c2 ? `:${c2}${Number(r2) + target.offset}` : '';
        const body = `${c1}${Number(r1) + target.offset}${end}`;
        return target.sheet === home ? body : `${quote(target.sheet)}!${body}`;
    }))).join('');
}

function fixValue(value: ExcelJS.CellValue, own: string, home: string, map: RefMap): ExcelJS.CellValue {
    if (value && typeof value === 'object') {
        if ('formula' in value && typeof value.formula === 'string') {
            return { ...value, formula: rewrite(value.formula, own, home, map) } as ExcelJS.CellValue;
        }
        if ('hyperlink' in value && typeof value.hyperlink === 'string' && value.hyperlink.startsWith('#')) {
            return { ...value, hyperlink: `#${rewrite(value.hyperlink.slice(1), own, home, map)}` } as ExcelJS.CellValue;
        }
    }
    return value;
}

function lastRow(sheet: ExcelJS.Worksheet): number {
    let last = 0;
    sheet.eachRow({ includeEmpty: false }, row => { last = row.number; });
    return last;
}

/**
 * groups: final sheet name → source sheet names in order. A final sheet that
 * is also its first source keeps that content in place.
 */
export function consolidate(workbook: ExcelJS.Workbook, groups: [string, string[], string?][]) {
    const map: RefMap = {};
    const plan: { home: string; sources: { name: string; offset: number }[]; title?: string }[] = [];
    for (const [home, sources, title] of groups) {
        const inPlace = sources[0] === home;
        let next = inPlace ? 0 : 3;
        const placed: { name: string; offset: number }[] = [];
        sources.forEach((name, i) => {
            const sheet = workbook.getWorksheet(name);
            if (!sheet) return;
            const offset = i === 0 && inPlace ? 0 : next;
            placed.push({ name, offset });
            map[name] = { sheet: home, offset };
            next = offset + lastRow(sheet) + GAP + 1;
        });
        plan.push({ home, sources: placed, title });
    }
    workbook.eachSheet(sheet => { if (!map[sheet.name]) map[sheet.name] = { sheet: sheet.name, offset: 0 }; });

    // Sheets that stay as they are (Cover) only need their references fixed.
    workbook.eachSheet(sheet => {
        if (plan.some(p => p.sources.some(s => s.name === sheet.name) && p.home !== sheet.name)) return;
        sheet.eachRow(row => row.eachCell(cell => { cell.value = fixValue(cell.value, sheet.name, sheet.name, map); }));
    });

    for (const { home, sources, title } of plan) {
        const target = workbook.getWorksheet(home) ?? workbook.addWorksheet(home);
        const meta = { titles: new Set<number>(), notes: new Set<number>() };
        parts.set(target, meta);
        if (title) {
            target.getCell(1, 1).value = title;
            target.getCell(1, 1).fill = { type: 'pattern', pattern: 'solid', fgColor: { argb: '00308C' } };
            target.getCell(2, 1).value = 'All figures in VND billion unless stated. Hard-coded data in blue, formulas in black.';
        }
        for (const { name, offset } of sources) {
            if (name === home) continue;
            const source = workbook.getWorksheet(name)!;
            meta.titles.add(offset + 1);
            meta.notes.add(offset + 2);
            source.columns?.forEach((col, i) => {
                const t = target.getColumn(i + 1);
                t.width = Math.max(t.width ?? 0, col.width ?? 0) || undefined;
            });
            source.eachRow({ includeEmpty: true }, row => {
                const tr = target.getRow(row.number + offset);
                if (row.height) tr.height = row.height;
                row.eachCell({ includeEmpty: true }, cell => {
                    const t = tr.getCell(Number(cell.col));
                    t.value = fixValue(cell.value, name, home, map);
                    t.style = JSON.parse(JSON.stringify(cell.style ?? {}));
                    if (cell.note) t.note = cell.note;
                    if (cell.dataValidation) t.dataValidation = cell.dataValidation;
                });
            });
            for (const range of source.model.merges) {
                const [a, b] = range.split(':');
                const s = source.getCell(a);
                const e = source.getCell(b ?? a);
                try {
                    target.mergeCells(Number(s.row) + offset, Number(s.col), Number(e.row) + offset, Number(e.col));
                } catch { /* overlapping merge: keep the cells unmerged */ }
            }
            workbook.removeWorksheet(source.id);
        }
    }
}
