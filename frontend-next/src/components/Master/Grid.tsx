'use client';

import { useState } from 'react';
import { DataTable, SortableHeader } from '@/components/ui/DataTable';
import type { Page } from './api';
import type { Copy } from './copy';
import { card, faint } from './styles';

type GridProps = {
    page: Page;
    copy: Copy;
    busy: boolean;
    sort?: string;
    descending?: boolean;
    onSort?: (column: string) => void;
};

/** One page of rows. Values are shown exactly as stored; click a cell to read all of it. */
export default function Grid({ page, copy, busy, sort, descending, onSort }: GridProps) {
    const [open, setOpen] = useState('');
    const numeric = page.columns.map((_, index) => page.rows.some(row => typeof row[index] === 'number')
        && page.rows.every(row => row[index] === null || typeof row[index] === 'number'));

    if (!page.rows.length) return <p className={`${card} ${faint}`}>{copy.noRows}</p>;
    return (
        <div className={`max-h-[70vh] overflow-auto rounded-xl border border-slate-200 bg-white dark:border-slate-800 dark:bg-slate-900 ${busy ? 'opacity-60' : ''}`} aria-busy={busy}>
            <DataTable variant="compact" className="border-separate border-spacing-0">
                <thead className="sticky top-0 z-10">
                    <tr>{page.columns.map((name, index) => onSort
                        ? <SortableHeader key={index} align={numeric[index] ? 'right' : 'left'} onSort={() => onSort(name)}
                            direction={sort === name ? (descending ? 'desc' : 'asc') : undefined}>{name}</SortableHeader>
                        : <th key={index} scope="col" className={numeric[index] ? 'text-right' : 'text-left'}>{name}</th>)}</tr>
                </thead>
                <tbody>
                    {page.rows.map((row, line) => <tr key={line}>{row.map((value, index) => {
                        const id = `${line}:${index}`;
                        return (
                            <td key={index} onClick={() => setOpen(open === id || window.getSelection()?.toString() ? '' : id)}
                                className={`align-top ${numeric[index] ? 'text-right' : 'text-left'} ${open === id
                                    ? 'min-w-80 max-w-xl whitespace-pre-wrap break-words' : 'max-w-72 truncate whitespace-nowrap'}`}>
                                {value === null ? <span className="text-slate-400 dark:text-slate-600">NULL</span> : String(value)}
                            </td>
                        );
                    })}</tr>)}
                </tbody>
            </DataTable>
        </div>
    );
}
