import type { LayoutRow } from './types';

export interface OutlineRow extends LayoutRow {
    id: number;
    /** Set only on lines that have detail lines under them. */
    open?: boolean;
}

/**
 * Lines worth showing, as a folding outline: lines empty in every period are left out,
 * and detail lines appear only under an opened parent. `all` lists every line that can open.
 */
export function outline(layout: LayoutRow[], periods: Record<string, unknown>[], opened: ReadonlySet<number>) {
    const parents: number[] = [];
    const path: number[] = [];
    layout.forEach((row, i) => {
        while (path.length && layout[path[path.length - 1]].indent >= row.indent) path.pop();
        parents.push(path.length ? path[path.length - 1] : -1);
        path.push(i);
    });
    const used = layout.map(row => row.key !== '' && periods.some(period => Number(period[row.key] ?? 0) !== 0));
    const all = new Set<number>();
    // Children come after their parent, so one backward pass carries "has data" all the way up.
    for (let i = layout.length - 1; i >= 0; i--) {
        if (used[i] && parents[i] >= 0) {
            used[parents[i]] = true;
            all.add(parents[i]);
        }
    }
    const visible: boolean[] = [];
    const rows: OutlineRow[] = [];
    layout.forEach((row, i) => {
        const parent = parents[i];
        visible.push(used[i] && (parent < 0 || (visible[parent] && opened.has(parent))));
        if (visible[i]) rows.push({ ...row, id: i, ...(all.has(i) ? { open: opened.has(i) } : {}) });
    });
    return { rows, all };
}
