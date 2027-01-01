'use client';

import { type FormEvent, useCallback, useEffect, useRef, useState } from 'react';
import Pagination from '@/components/ui/Pagination';
import { errorText, type Filter, type Page, type Query, type Table } from './api';
import { fill, type Copy } from './copy';
import Grid from './Grid';
import type { Workspace } from './Master';
import { alert, card, faint, input, label, primary, quiet, secondary } from './styles';

const FIRST_COLUMNS = 30; // statement tables have up to 1,411
const SIZES = [50, 100, 200];

/** Rows of one table. The parent gives it a new key for each table, so nothing carries over. */
export default function Browse({ db, table, copy, locale, call, onFile }: Workspace & { db: string; table: Table }) {
    const names = table.columns.map(column => column.name);
    const [draft, setDraft] = useState<Filter[]>([]);
    const [filters, setFilters] = useState<Filter[]>([]);
    const [columns, setColumns] = useState(names.slice(0, FIRST_COLUMNS));
    const [picking, setPicking] = useState(false);
    const [find, setFind] = useState('');
    const [allColumns, setAllColumns] = useState(true);
    const [sort, setSort] = useState<{ column?: string; descending: boolean }>({ descending: false });
    const [size, setSize] = useState(SIZES[0]);
    const [number, setNumber] = useState(1);
    const [page, setPage] = useState<Page | null>(null);
    const [total, setTotal] = useState<number | null>(null);
    const [busy, setBusy] = useState(false);
    const [error, setError] = useState('');
    const latest = useRef(0);

    const query = useCallback((chosen: string[]): Query => ({
        db, table: table.name, filters, columns: chosen, sort: sort.column, descending: sort.descending,
    }), [db, table.name, filters, sort]);

    useEffect(() => {
        const turn = ++latest.current;
        setBusy(true);
        setError('');
        call<Page>('rows', { ...query(columns), offset: (number - 1) * size, limit: size })
            .then(answer => { if (turn === latest.current) setPage(answer); })
            .catch(problem => { if (turn === latest.current) { setPage(null); setError(errorText(problem, copy)); } })
            .finally(() => { if (turn === latest.current) setBusy(false); });
    }, [call, query, columns, number, size, copy]);

    useEffect(() => {
        let current = true;
        setTotal(null);
        // Without a total the pages still work, so a failed count needs no message.
        call<{ count: number }>('count', { db, table: table.name, filters })
            .then(answer => { if (current) setTotal(answer.count); }).catch(() => {});
        return () => { current = false; };
    }, [call, db, table.name, filters]);

    function change(index: number, part: Partial<Filter>) {
        setDraft(items => items.map((item, place) => place === index ? { ...item, ...part } : item));
    }
    function apply(event: FormEvent) {
        event.preventDefault();
        setNumber(1);
        setFilters(draft);
    }
    function sortBy(column: string) {
        setNumber(1);
        // Ascending, then descending, then the table's own order.
        setSort(old => old.column !== column ? { column, descending: false } : old.descending ? { descending: false } : { column, descending: true });
    }
    function toggle(name: string) {
        setColumns(old => old.includes(name) ? old.filter(item => item !== name) : names.filter(item => item === name || old.includes(item)));
    }

    const first = (number - 1) * size + 1;
    const hidden = names.length - columns.length;
    return <div className="space-y-4">
        <form onSubmit={apply} className={`${card} space-y-3`}>
            {draft.map((item, index) => <div key={index} className="grid grid-cols-2 gap-2 sm:grid-cols-[minmax(0,1fr)_170px_minmax(0,1fr)_auto]">
                <select aria-label={copy.column} className={input} value={item.column} onChange={event => change(index, { column: event.target.value })}>
                    {names.map(name => <option key={name}>{name}</option>)}
                </select>
                <select aria-label={copy.condition} className={input} value={item.operator}
                    onChange={event => change(index, { operator: event.target.value as Filter['operator'] })}>
                    {Object.entries(copy.operators).map(([id, text]) => <option key={id} value={id}>{text}</option>)}
                </select>
                <input aria-label={copy.value} placeholder={copy.value} className={`${input} disabled:opacity-50`} value={item.value}
                    disabled={item.operator === 'empty' || item.operator === 'filled'} onChange={event => change(index, { value: event.target.value })} />
                <button type="button" className={secondary} onClick={() => setDraft(items => items.filter((_, place) => place !== index))}>{copy.removeFilter}</button>
            </div>)}
            <div className="flex flex-wrap items-center gap-2">
                <button type="button" className={secondary} disabled={draft.length >= 20}
                    onClick={() => setDraft(items => [...items, { column: names[0], operator: 'contains', value: '' }])}>{copy.addFilter}</button>
                {(draft.length > 0 || filters.length > 0) && <>
                    <button type="submit" className={primary}>{copy.apply}</button>
                    <button type="button" className={quiet} onClick={() => { setDraft([]); setFilters([]); setNumber(1); }}>{copy.clear}</button>
                </>}
                <button type="button" className={secondary} aria-expanded={picking} onClick={() => setPicking(!picking)}>{copy.columns}</button>
                <span className={faint}>{fill(copy.columnsShown, { shown: columns.length, total: names.length })}</span>
            </div>
            {picking && <fieldset className="space-y-3 border-t border-slate-200 pt-3 dark:border-slate-800">
                <legend className="sr-only">{copy.columns}</legend>
                <div className="flex flex-wrap items-center gap-2">
                    <input aria-label={copy.findColumn} placeholder={copy.findColumn} className={`${input} sm:max-w-64`} value={find} onChange={event => setFind(event.target.value)} />
                    <button type="button" className={quiet} onClick={() => setColumns(names)}>{copy.showAll}</button>
                    <button type="button" className={quiet} onClick={() => setColumns(names.slice(0, 1))}>{copy.showNone}</button>
                </div>
                <div className="grid max-h-60 grid-cols-2 gap-x-4 gap-y-1 overflow-y-auto sm:grid-cols-3 lg:grid-cols-5">
                    {names.filter(name => name.toLowerCase().includes(find.trim().toLowerCase())).map(name =>
                        <label key={name} className="flex min-w-0 items-center gap-2 py-1 text-sm">
                            <input type="checkbox" className="size-4 accent-blue-600" checked={columns.includes(name)}
                                disabled={columns.length === 1 && columns[0] === name} onChange={() => toggle(name)} />
                            <span className="truncate" title={name}>{name}</span>
                        </label>)}
                </div>
            </fieldset>}
        </form>

        <div className="flex flex-wrap items-center justify-between gap-3">
            <p className={faint} aria-live="polite">{[
                page?.rows.length ? fill(copy.rowRange, { from: first.toLocaleString(locale), to: (first + page.rows.length - 1).toLocaleString(locale) }) : '',
                total === null ? '' : fill(copy.rowCount, { count: total.toLocaleString(locale) }),
            ].filter(Boolean).join(' / ') || (busy ? copy.loading : '')}</p>
            <div className="flex flex-wrap items-center gap-2">
                {hidden > 0 && <label className="flex items-center gap-2 text-sm">
                    <input type="checkbox" className="size-4 accent-blue-600" checked={allColumns} onChange={event => setAllColumns(event.target.checked)} />{copy.allColumns}
                </label>}
                <button type="button" className={secondary} onClick={() => onFile(query(allColumns ? [] : columns), 'csv')}>{copy.downloadCsv}</button>
                <button type="button" className={secondary} onClick={() => onFile(query(allColumns ? [] : columns), 'xlsx')}>{copy.downloadExcel}</button>
            </div>
        </div>
        {error && <p role="alert" className={alert}>{error}</p>}
        {page && <Grid page={page} copy={copy} busy={busy} sort={sort.column} descending={sort.descending} onSort={sortBy} />}
        <div className="flex flex-wrap items-center justify-center gap-3">
            <Pagination page={number} totalPages={total === null ? undefined : Math.ceil(total / size)} hasNext={page?.more ?? false} disabled={busy} onPageChange={setNumber} />
            <label className={label}>
                <span className="sr-only">{copy.pageSize}</span>
                <select className={input} value={size} onChange={event => { setSize(Number(event.target.value)); setNumber(1); }}>
                    {SIZES.map(value => <option key={value} value={value}>{fill(copy.perPage, { count: value })}</option>)}
                </select>
            </label>
        </div>
    </div>;
}
