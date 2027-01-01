'use client';

import { type ReactNode, useEffect, useMemo, useRef, useState } from 'react';
import LabelLanguage from '@/components/Downloads/LabelLanguage';
import { columnLabel, type Dataset, datasetGroups, datasetNote, datasetShortName, datasetSummary, symbolGroups } from '@/components/Downloads/marketDatasets';
import SymbolPicker, { splitSymbols } from '@/components/Downloads/SymbolPicker';
import SegmentedControl from '@/components/ui/SegmentedControl';
import { apiUrl } from '@/lib/api/core';
import { apiFetch } from '@/lib/api/fetch';
import { downloadExport, ExportError } from '@/lib/exportJob';
import { localizedCopy } from '@/lib/i18n/copy';
import { dataLang, locales } from '@/lib/i18n/localePath';
import type { Lang } from '@/lib/i18n/translations';

type Ticker = { symbol: string; name: string; en_name?: string };
type Format = 'csv' | 'xlsx' | 'dta';

const MAX_ROWS = 100_000;
// The default dataset: what most people come for.
const FIRST_DATASET = 'adjusted-prices';
const field = 'h-9 rounded-lg border border-slate-300 bg-white px-2 text-sm outline-none focus:border-teal-500 focus:ring-2 focus:ring-teal-500/20 dark:border-slate-700 dark:bg-slate-950';
const pill = (active: boolean) => `rounded-lg border px-3 py-1.5 text-sm ${active
    ? 'border-teal-500 bg-teal-50 font-semibold text-teal-800 dark:bg-teal-950/40 dark:text-teal-200'
    : 'border-slate-200 text-slate-600 hover:border-teal-500 dark:border-slate-700 dark:text-slate-300'}`;
const linkButton = 'text-xs font-semibold text-teal-700 dark:text-teal-400';

const yearsBefore = (day: string, years: number) => {
    const date = new Date(`${day}T00:00:00Z`);
    date.setUTCFullYear(date.getUTCFullYear() - years);
    date.setUTCDate(date.getUTCDate() + 1);
    return date.toISOString().slice(0, 10);
};

function Row({ title, children }: { title: string; children: ReactNode }) {
    return (
        <div className="grid gap-2 px-4 py-4 sm:px-5 md:grid-cols-[130px_minmax(0,1fr)] md:gap-5">
            <h2 className="text-sm font-semibold md:pt-1.5">{title}</h2>
            <div className="min-w-0">{children}</div>
        </div>
    );
}

/** Market data as one compact query form: dataset, period, symbols, variables, file. */
export default function MarketDownloads({ lang, tickers }: { lang: Lang; tickers: Ticker[] }) {
    const copy = localizedCopy[lang].components_Downloads_MarketDownloads;
    const locale = locales[lang];
    const [catalog, setCatalog] = useState<Dataset[]>([]);
    const [datasetId, setDatasetId] = useState(FIRST_DATASET);
    const [from, setFrom] = useState('');
    const [to, setTo] = useState('');
    const [year, setYear] = useState(0);
    const [query, setQuery] = useState('');
    const [everySymbol, setEverySymbol] = useState(false);
    const [skipped, setSkipped] = useState<string[]>([]);
    const [format, setFormat] = useState<Format>('csv');
    const [labelLang, setLabelLang] = useState<string>(dataLang(lang));
    const [csvLabels, setCsvLabels] = useState('');
    const [busy, setBusy] = useState(false);
    const [message, setMessage] = useState('');
    const [failed, setFailed] = useState(false);
    const [retry, setRetry] = useState(0);
    const request = useRef<AbortController | null>(null);

    useEffect(() => {
        const controller = new AbortController();
        apiFetch(apiUrl('/exports/catalog'), { signal: controller.signal, cache: 'no-store' })
            .then(async response => {
                if (!response.ok) throw new Error();
                const { datasets } = await response.json() as { datasets: Dataset[] };
                if (controller.signal.aborted) return;
                setCatalog(datasets);
                if (!datasets.find(item => item.id === FIRST_DATASET)?.available) {
                    setDatasetId(datasets.find(item => item.available)?.id ?? FIRST_DATASET);
                }
                setFailed(false);
            })
            .catch(() => { if (!controller.signal.aborted) setFailed(true); });
        return () => controller.abort();
    }, [retry]);
    useEffect(() => () => request.current?.abort(), []);

    const dataset = catalog.find(item => item.id === datasetId);
    const options = useMemo(() => {
        if (!dataset?.symbols) return [];
        if (!dataset.options.length) return tickers.map(item => ({ symbol: item.symbol, name: (lang !== 'vi' && item.en_name) || item.name }));
        return dataset.options.map(({ symbol, name }) => ({ symbol, name: name[dataLang(lang)] }));
    }, [dataset, lang, tickers]);

    const groups = useMemo(() => dataset ? symbolGroups(dataset, lang) : [], [dataset, lang]);

    if (!dataset) {
        return <section className="rounded-xl border border-slate-200 bg-white p-5 text-sm dark:border-slate-800 dark:bg-slate-900">
            {failed
                ? <p role="alert" className="text-rose-600">{copy.catalogError} <button type="button" className="underline" onClick={() => setRetry(value => value + 1)}>{copy.retry}</button></p>
                : <p role="status" className="text-slate-500">{copy.loading}</p>}
        </section>;
    }

    const showDate = (day: string) => new Date(`${day}T00:00:00Z`).toLocaleDateString(locale, { timeZone: 'UTC' });
    const columns = dataset.standard_columns;
    const examples = dataset.examples.standard ?? {};
    const example = (column: string) => typeof examples[column] === 'number' ? examples[column].toLocaleString(locale, { maximumFractionDigits: 2 }) : examples[column] ?? '–';
    const chosen = columns.filter(column => !skipped.includes(column));
    const symbols = splitSymbols(query);
    const all = everySymbol && !dataset.require_symbols;
    const byYear = format === 'xlsx' && dataset.dated;
    const lastYear = Number(dataset.last_date?.slice(0, 4));
    const firstYear = Number(dataset.first_date?.slice(0, 4));
    const excelYear = Math.min(Math.max(year || lastYear, firstYear), lastYear);
    const period = byYear ? String(excelYear) : !dataset.dated ? copy.snapshot
        : !from && !to ? copy.allDates : `${from ? showDate(from) : '…'} – ${to ? showDate(to) : '…'}`;
    const missingSymbols = dataset.symbols && !all && !symbols.length;
    // Every symbol: judge by the size of the last year, as earlier years hold fewer rows.
    const end = to || dataset.last_date || '';
    const years = byYear ? 1 : from ? Math.max(0, (Date.parse(end) - Date.parse(from)) / 86_400_000 + 1) / 365 : Infinity;
    const estimate = !dataset.symbols || all ? Math.min(dataset.rows ?? 0, years === Infinity ? Infinity : Math.round((dataset.rows_last_year ?? 0) * years)) : 0;
    const tooMany = estimate > MAX_ROWS;
    const ready = dataset.available && !missingSymbols && symbols.length <= 50 && chosen.length > 0 && !tooMany && !(from && to && from > to);

    const choose = (id: string) => {
        setDatasetId(id); setFrom(''); setTo(''); setYear(0); setQuery('');
        // Small datasets fit in one file, so nobody has to list symbols first.
        setEverySymbol((catalog.find(item => item.id === id)?.rows ?? Infinity) <= MAX_ROWS);
        setSkipped([]); setMessage('');
    };
    const toggle = (column: string) => setSkipped(value => value.includes(column) ? value.filter(item => item !== column) : [...value, column]);

    async function download() {
        if (!dataset || !ready || busy) return;
        const controller = new AbortController();
        request.current = controller;
        setBusy(true);
        setMessage('');
        const params = new URLSearchParams({ dataset: dataset.id, format, layout: 'standard' });
        const labels = format === 'csv' ? csvLabels : labelLang;
        if (labels) params.set('label_lang', labels);
        if (chosen.length < columns.length) params.set('columns', chosen.join(','));
        if (byYear) {
            params.set('from', `${excelYear}-01-01`);
            params.set('to', `${excelYear}-12-31`);
        } else if (dataset.dated) {
            if (from) params.set('from', from);
            if (to) params.set('to', to);
        }
        if (dataset.symbols && !all) params.set('symbols', symbols.join(','));
        try {
            const { rows } = await downloadExport('market', params, controller.signal);
            setMessage(rows ? copy.rows.replace('{count}', rows.toLocaleString(locale)) : copy.done);
        } catch (error) {
            if (controller.signal.aborted) return;
            const errors: Record<number, string> = { 400: copy.badFilters, 404: copy.noMatch, 413: copy.tooLarge, 429: copy.limit };
            setMessage(errors[error instanceof ExportError ? error.status : 0] ?? copy.error);
        } finally {
            if (!controller.signal.aborted) setBusy(false);
        }
    }

    const ranges: [string, string][] = dataset.last_date ? [
        [copy.allDates, ''], [copy.lastYear, yearsBefore(dataset.last_date, 1)],
        ...[3, 5].map((count): [string, string] => [copy.lastYears.replace('{count}', String(count)), yearsBefore(dataset.last_date!, count)]),
    ] : [];
    const symbolText = all ? copy.everything : symbols.length > 3 ? `${symbols.length} ${copy.symbolCount}` : symbols.join(', ');
    const problem = tooMany ? copy.tooMany.replace('{count}', estimate.toLocaleString(locale)) : missingSymbols ? copy.noSymbols : !chosen.length ? copy.noVariables : '';
    return (
        <div className="divide-y divide-slate-200 rounded-xl border border-slate-200 bg-white dark:divide-slate-800 dark:border-slate-800 dark:bg-slate-900">
            <fieldset disabled={busy} onChange={() => setMessage('')} onClick={() => setMessage('')} className="min-w-0 divide-y divide-slate-200 dark:divide-slate-800">
                <Row title={copy.dataset}>
                    <div className="space-y-2">
                        {datasetGroups(catalog, lang).map(group => (
                            <div key={group.name} role="group" aria-label={group.name} className="gap-3 sm:flex">
                                <span className="block w-24 shrink-0 pb-1 text-xs text-slate-500 sm:pt-2">{group.name}</span>
                                <div className="flex flex-wrap gap-2">
                                    {group.items.map(item => (
                                        <button key={item.id} type="button" aria-pressed={item.id === datasetId} disabled={!item.available}
                                            title={item.available ? undefined : copy.unavailable} onClick={() => choose(item.id)}
                                            className={`${pill(item.id === datasetId)} disabled:opacity-40`}>{datasetShortName(item, lang)}</button>
                                    ))}
                                </div>
                            </div>
                        ))}
                    </div>
                    <p className="mt-3 text-sm text-slate-500">{datasetSummary(dataset, lang)} {datasetNote(dataset, lang)}</p>
                </Row>
                {dataset.dated && <Row title={copy.dates}>
                    {byYear ? <div className="flex flex-wrap items-center gap-3">
                        <select aria-label={copy.excelYear} className={`${field} w-28`} value={excelYear} onChange={event => setYear(+event.target.value)}>
                            {Array.from({ length: lastYear - firstYear + 1 }, (_, index) => lastYear - index).map(value => <option key={value}>{value}</option>)}
                        </select>
                        <span className="text-xs text-slate-500">{copy.excelYearNote}</span>
                    </div> : <div className="flex flex-wrap items-center gap-2">
                        {ranges.map(([label, start]) => {
                            const active = from === start && !to;
                            return <button key={label} type="button" aria-pressed={active} onClick={() => { setFrom(start); setTo(''); }} className={pill(active)}>{label}</button>;
                        })}
                        <span className="flex items-center gap-2">
                            <input type="date" aria-label={copy.from} className={field} value={from} min={dataset.first_date ?? undefined} max={to || dataset.last_date || undefined} onChange={event => setFrom(event.target.value)} />
                            –
                            <input type="date" aria-label={copy.to} className={field} value={to} min={from || dataset.first_date || undefined} max={dataset.last_date ?? undefined} onChange={event => setTo(event.target.value)} />
                        </span>
                    </div>}
                    {!byYear && dataset.first_date && dataset.last_date && <p className="mt-2 text-xs text-slate-500">{copy.available.replace('{first}', showDate(dataset.first_date)).replace('{last}', showDate(dataset.last_date))}</p>}
                </Row>}
                {dataset.symbols && <Row title={copy.symbols}>
                    <div className="flex flex-wrap items-start gap-3">
                        {!dataset.require_symbols && <SegmentedControl ariaLabel={copy.symbols} value={all ? 'all' : 'pick'} onChange={value => setEverySymbol(value === 'all')}
                            options={[{ id: 'pick', label: copy.pick }, { id: 'all', label: copy.everything }]} />}
                        {!all && <div className="min-w-[240px] max-w-xl flex-1"><SymbolPicker value={query} onChange={setQuery} options={options} label={copy.symbols} hint={copy.symbolHint} unknownText={copy.unknown} /></div>}
                    </div>
                    {!all && groups.length > 0 && <div role="group" aria-label={copy.quickPick} className="mt-3 flex flex-wrap items-center gap-1.5">
                        <span className="mr-1 text-xs text-slate-500">{copy.quickPick}</span>
                        {groups.map(group => {
                            const text = group.symbols.join(', ');
                            return <button key={group.id} type="button" aria-pressed={query === text} onClick={() => setQuery(query === text ? '' : text)}
                                className={`rounded-lg border px-2.5 py-1 text-xs ${query === text ? 'border-teal-500 bg-teal-50 font-semibold text-teal-900 dark:bg-teal-950 dark:text-teal-100' : 'border-slate-200 text-slate-600 hover:border-teal-400 dark:border-slate-700 dark:text-slate-300'}`}>
                                {group.name} <span className="text-slate-400">{group.symbols.length}</span>
                            </button>;
                        })}
                    </div>}
                </Row>}
                <Row title={copy.variables}>
                    <div className="grid gap-x-5 gap-y-1.5 sm:grid-cols-2 lg:grid-cols-3">
                        {columns.map(column => (
                            <label key={column} title={`${column} · ${copy.example}: ${example(column)}`} className="flex min-w-0 cursor-pointer items-start gap-2 text-sm">
                                <input type="checkbox" className="mt-1 shrink-0 accent-teal-600" checked={!skipped.includes(column)} onChange={() => toggle(column)} />
                                <span className="min-w-0">{columnLabel(dataset, column, lang)}</span>
                            </label>
                        ))}
                    </div>
                    <p className="mt-3 flex flex-wrap gap-x-4 gap-y-1 text-xs text-slate-500">
                        <button type="button" className={linkButton} onClick={() => setSkipped(chosen.length === columns.length ? columns : [])}>{chosen.length === columns.length ? copy.clear : copy.selectAll}</button>
                        {copy.units}
                    </p>
                </Row>
                <Row title={copy.output}>
                    <div className="flex flex-wrap items-start gap-x-5 gap-y-3">
                        <SegmentedControl ariaLabel={copy.output} value={format} onChange={setFormat}
                            options={[{ id: 'csv', label: 'CSV', hint: copy.csv }, { id: 'xlsx', label: 'Excel', hint: copy.xlsx }, { id: 'dta', label: 'Stata', hint: copy.dta }]} />
                        <LabelLanguage market lang={lang} format={format} value={format === 'csv' ? csvLabels : labelLang} onChange={format === 'csv' ? setCsvLabels : setLabelLang} />
                    </div>
                </Row>
            </fieldset>
            <div className="flex flex-wrap items-center justify-between gap-3 rounded-b-xl bg-slate-50 px-4 py-3 dark:bg-slate-950 sm:px-5">
                <div className="min-w-0 flex-1 text-sm">
                    {problem ? <p role="status" className="text-amber-700 dark:text-amber-300">{problem}</p>
                        : <p className="text-slate-500">{[datasetShortName(dataset, lang), period, ...(dataset.symbols ? [symbolText] : []), `${copy.source}: ${dataset.source}`].join(' · ')}</p>}
                    {message && <p role="status" aria-live="polite" className="mt-1 font-medium">{message}</p>}
                </div>
                <button type="button" onClick={download} disabled={!ready || busy}
                    className="w-full rounded-lg bg-teal-700 px-6 py-2.5 text-sm font-bold text-white disabled:opacity-50 sm:w-auto">{busy ? copy.preparing : copy.download}</button>
            </div>
        </div>
    );
}
