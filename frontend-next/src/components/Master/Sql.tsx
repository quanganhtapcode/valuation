'use client';

import { useRef, useState } from 'react';
import Pagination from '@/components/ui/Pagination';
import { errorText, newId, type Page, type Table } from './api';
import { fill } from './copy';
import Grid from './Grid';
import type { Workspace } from './Master';
import { alert, card, faint, label, primary, quiet, secondary } from './styles';

const DRAFT = 'master-sql'; // survives signing in again in the same tab
const SIZE = 100;

const firstLook = (table: string) => `SELECT *\nFROM "${table.replaceAll('"', '""')}"\nLIMIT 100`;

export default function Sql({ db, tables, copy, locale, call, onFile }: Workspace & { db: string; tables: Table[] }) {
    const [text, setText] = useState(() => sessionStorage.getItem(DRAFT) || (tables[0] ? firstLook(tables[0].name) : 'SELECT 1'));
    const [shown, setShown] = useState<{ db: string; sql: string; number: number; page: Page } | null>(null);
    const [running, setRunning] = useState('');
    const [error, setError] = useState('');
    const latest = useRef('');

    function write(value: string) {
        setText(value);
        sessionStorage.setItem(DRAFT, value);
    }
    async function run(sql: string, number: number, source = db) {
        if (running || !sql.trim()) return;
        const id = newId();
        latest.current = id;
        setRunning(id);
        setError('');
        try {
            const page = await call<Page>('rows', { id, db: source, sql, offset: (number - 1) * SIZE, limit: SIZE });
            setShown({ db: source, sql, number, page });
        } catch (problem) {
            if (number === 1) setShown(null);
            setError(errorText(problem, copy));
        } finally {
            if (latest.current === id) setRunning('');
        }
    }

    const first = shown ? (shown.number - 1) * SIZE + 1 : 0;
    return <div className="space-y-4">
        <form className={`${card} space-y-3`} onSubmit={event => { event.preventDefault(); void run(text, 1); }}>
            <label className={label}>{copy.sqlLabel}
                <textarea value={text} rows={8} spellCheck={false} autoCapitalize="off" autoCorrect="off" onChange={event => write(event.target.value)}
                    onKeyDown={event => { if (event.key === 'Enter' && (event.ctrlKey || event.metaKey)) { event.preventDefault(); void run(text, 1); } }}
                    className="w-full resize-y rounded-lg border border-slate-300 bg-white p-3 font-mono text-sm font-normal text-slate-900 outline-none focus:border-blue-500 focus:ring-2 focus:ring-blue-500/20 dark:border-slate-700 dark:bg-slate-950 dark:text-slate-100" />
            </label>
            <div className="flex flex-wrap items-center gap-2">
                <button type="submit" className={primary} disabled={Boolean(running) || !text.trim()}>{running ? copy.loading : copy.run}</button>
                {running && <button type="button" className={secondary} onClick={() => { void call(`cancel/${running}`, {}).catch(() => {}); }}>{copy.stop}</button>}
                <button type="button" className={secondary} disabled={!text.trim()} onClick={() => onFile({ db, sql: text }, 'csv')}>{copy.downloadCsv}</button>
                <button type="button" className={secondary} disabled={!text.trim()} onClick={() => onFile({ db, sql: text }, 'xlsx')}>{copy.downloadExcel}</button>
                <span className={`hidden sm:inline ${faint}`}>{copy.shortcut}</span>
            </div>
            <details>
                <summary className="cursor-pointer text-sm font-medium">{copy.tablesHelp}</summary>
                <ul className="mt-2 max-h-72 space-y-2 overflow-y-auto">{tables.map(table => <li key={table.name} className="text-sm">
                    <button type="button" className={quiet} title={fill(copy.insert, { table: table.name })} onClick={() => write(firstLook(table.name))}>{table.name}</button>
                    <span className="break-words font-mono text-xs text-slate-500 dark:text-slate-400">{table.columns.map(column => column.name).join(', ')}</span>
                </li>)}</ul>
            </details>
        </form>
        {error && <p role="alert" className={`break-words ${alert}`}>{error}</p>}
        {shown && <>
            <p className={faint} aria-live="polite">{[
                shown.page.rows.length ? fill(copy.rowRange, { from: first.toLocaleString(locale), to: (first + shown.page.rows.length - 1).toLocaleString(locale) }) : '',
                fill(copy.seconds, { time: shown.page.seconds.toLocaleString(locale) }),
            ].filter(Boolean).join(' · ')}</p>
            <Grid page={shown.page} copy={copy} busy={Boolean(running)} />
            {(shown.number > 1 || shown.page.more) && <Pagination page={shown.number} hasNext={shown.page.more} disabled={Boolean(running)}
                onPageChange={number => { void run(shown.sql, number, shown.db); }} />}
        </>}
    </div>;
}
