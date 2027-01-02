'use client';

import { useCallback, useEffect, useRef, useState } from 'react';
import PageHeader from '@/components/layout/PageHeader';
import PageTabs from '@/components/ui/PageTabs';
import { locales } from '@/lib/i18n/localePath';
import type { Lang } from '@/lib/i18n/translations';
import { ask, errorText, type FileJob, fileSize, type Format, MasterError, type Query, save, type Source, type Table } from './api';
import Browse from './Browse';
import Datasets from './Datasets';
import { copies, fill, type Copy } from './copy';
import Files, { isActive } from './Files';
import SignIn from './SignIn';
import Sql from './Sql';
import { alert, card, faint, input, label, secondary } from './styles';

export type Session = { configured: boolean; signed_in: boolean; csrf?: string };
type View = 'financials' | 'market' | 'browse' | 'sql';
type Call = <T>(path: string, body?: object) => Promise<T>;
export type Workspace = { copy: Copy; locale: string; call: Call; onFile: (query: Query, format: Format) => void };

const SET_PASSWORD = 'cd /var/www/valuation && .venv/bin/python -m backend.master.password';

const sourceName = (source: Source, copy: Copy) => copy.names[source.id] ?? source.id;

/** The owner's private page. The server checks the session on every request; this only draws it. */
export default function Master({ lang, session }: { lang: Lang; session: Session | null }) {
    const copy = copies[lang];
    const [csrf, setCsrf] = useState(session?.csrf ?? '');
    const [note, setNote] = useState('');
    const end = useCallback((text: string) => { setNote(text); setCsrf(''); }, []);

    if (csrf) return <Data lang={lang} copy={copy} locale={locales[lang]} csrf={csrf} onEnd={end} />;
    return <div className="page-shell">
        <PageHeader title={copy.title} accent={copy.accent} color="blue" subtitle={copy.signInSubtitle} showSubtitle />
        {!session ? <p role="alert" className={alert}>{copy.offline}</p>
            : session.configured ? <SignIn copy={copy} note={note} onDone={setCsrf} />
                : <div className={`${card} max-w-2xl space-y-3 text-sm`}>
                    <p>{copy.locked}</p>
                    <code className="block overflow-x-auto whitespace-nowrap rounded-lg bg-slate-100 p-3 text-xs dark:bg-slate-950">{SET_PASSWORD}</code>
                </div>}
    </div>;
}

function Data({ lang, copy, locale, csrf, onEnd }: { lang: Lang; copy: Copy; locale: string; csrf: string; onEnd: (note: string) => void }) {
    const [view, setView] = useState<View>('financials');
    const [sqlOpened, setSqlOpened] = useState(false);
    const raw = view === 'browse' || view === 'sql';
    const [rawOpened, setRawOpened] = useState(false);
    const [sources, setSources] = useState<Source[]>([]);
    const [db, setDb] = useState('');
    const [loaded, setLoaded] = useState<{ db: string; tables: Table[] } | null>(null);
    const [tableName, setTableName] = useState('');
    const [files, setFiles] = useState<FileJob[]>([]);
    const [error, setError] = useState('');
    const wanted = useRef(new Set<string>()); // files to download once they are ready

    const call = useCallback<Call>(async (path, body) => {
        try {
            return await ask(path, csrf, body);
        } catch (problem) {
            if (problem instanceof MasterError && problem.code === 'UNAUTHORIZED') onEnd(copy.expired);
            throw problem;
        }
    }, [csrf, copy, onEnd]);
    const show = useCallback((problem: unknown) => setError(errorText(problem, copy)), [copy]);

    useEffect(() => {
        call<{ sources: Source[] }>('sources').then(answer => {
            const sorted = answer.sources.sort((one, other) => sourceName(one, copy).localeCompare(sourceName(other, copy), locale));
            setSources(sorted);
            setDb(old => old || sorted[0]?.id || '');
        }).catch(show);
        call<{ files: FileJob[] }>('files').then(answer => setFiles(answer.files)).catch(() => {});
    }, [call, show, copy, locale]);

    useEffect(() => {
        if (!db || !rawOpened) return;
        let current = true;
        setError('');
        call<{ tables: Table[] }>('tables', { db }).then(answer => {
            if (!current) return;
            setLoaded({ db, tables: answer.tables });
            // Open on data rather than on an updater's notes.
            setTableName((answer.tables.find(item => !/meta|(^|_)log$|_status$/.test(item.name)) ?? answer.tables[0])?.name ?? '');
        }).catch(problem => { if (current) show(problem); });
        return () => { current = false; };
    }, [db, rawOpened, call, show]);

    const active = files.some(isActive);
    useEffect(() => {
        if (!active) return;
        const timer = setInterval(() => {
            call<{ files: FileJob[] }>('files').then(answer => {
                setFiles(answer.files);
                for (const job of answer.files) {
                    if (!isActive(job) && wanted.current.delete(job.id) && job.state === 'ready') save(job);
                }
            }).catch(() => {});
        }, 1500);
        return () => clearInterval(timer);
    }, [active, call]);

    const onFile = useCallback((query: Query, format: Format) => {
        setError('');
        call<FileJob>('files', { ...query, format }).then(job => {
            wanted.current.add(job.id);
            setFiles(old => [job, ...old]);
        }).catch(show);
    }, [call, show]);

    const source = sources.find(item => item.id === db);
    // Until the new database's tables arrive, the old ones must not be shown under its name.
    const tables = loaded?.db === db ? loaded.tables : null;
    const table = tables?.find(item => item.name === tableName);
    const workspace = { copy, locale, call, onFile };
    return <div className="page-shell">
        <PageHeader title={copy.title} accent={copy.accent} color="blue" subtitle={copy.subtitle}
            actions={<button type="button" className={`${secondary} self-start`} onClick={() => { call('logout', {}).then(() => onEnd('')).catch(show); }}>{copy.signOut}</button>}>
            <PageTabs name="master" color="blue" ariaLabel={copy.views} value={view}
                onChange={value => {
                    setView(value);
                    if (value === 'sql') setSqlOpened(true);
                    if (value === 'browse' || value === 'sql') setRawOpened(true);
                }}
                tabs={[{ id: 'financials', label: copy.financials }, { id: 'market', label: copy.market }, { id: 'browse', label: copy.browse }, { id: 'sql', label: copy.sql }]} />
        </PageHeader>
        <Files files={files} copy={copy} locale={locale} onCancel={id => { call(`cancel/${id}`, {}).catch(show); }}
            onRemove={id => { call<{ files: FileJob[] }>(`files/${id}/remove`, {}).then(answer => setFiles(answer.files)).catch(show); }} />
        {error && <p role="alert" className={`mb-4 ${alert}`}>{error}</p>}
        <Datasets view={view} lang={lang} copy={copy} onFile={onFile} />
        {raw && <div className="mb-4 grid gap-4 sm:grid-cols-2">
            <label className={label}>{copy.database}
                <select className={input} value={db} onChange={event => setDb(event.target.value)}>
                    {sources.map(item => <option key={item.id} value={item.id}>{`${sourceName(item, copy)} · ${fileSize(item.size, locale)}`}</option>)}
                </select>
                {source && <span className={`font-normal ${faint}`}>{fill(copy.updated, { time: new Date(source.updated * 1000).toLocaleString(locale) })}</span>}
            </label>
            {view === 'browse' && <label className={label}>{copy.table}
                <select className={input} value={tableName} disabled={!tables?.length} onChange={event => setTableName(event.target.value)}>
                    {tables?.map(item => <option key={item.name} value={item.name}>{item.name}{item.view ? ` (${copy.view})` : ''}{copy.tables[item.name] ? ` · ${copy.tables[item.name]}` : ''}</option>)}
                </select>
            </label>}
        </div>}
        {raw && !tables && !error && <p role="status" className={faint}>{copy.loading}</p>}
        {raw && tables?.length === 0 && <p className={faint}>{copy.noTables}</p>}
        <div role="tabpanel" id="master-panel-browse" aria-labelledby="master-tab-browse" hidden={view !== 'browse'}>
            {table && <Browse key={`${db}/${table.name}`} db={db} table={table} {...workspace} />}
        </div>
        <div role="tabpanel" id="master-panel-sql" aria-labelledby="master-tab-sql" hidden={view !== 'sql'}>
            {sqlOpened && tables && <Sql db={db} tables={tables} {...workspace} />}
        </div>
    </div>;
}
