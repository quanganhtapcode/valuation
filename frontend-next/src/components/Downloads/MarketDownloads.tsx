'use client';

import { type ReactNode, useEffect, useMemo, useRef, useState } from 'react';
import LabelLanguage from '@/components/Downloads/LabelLanguage';
import { columnLabel, type Dataset, datasetGroups, datasetNote, datasetShortName, datasetSummary, symbolGroups, symbolSections } from '@/components/Downloads/marketDatasets';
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
/** The owner's page: no limits, and the file is made by its own private queue. */
type Owner = { onExport: (params: Record<string, string>) => void; symbolHint: string; excelHint: string };

const MAX_ROWS = 100_000;
// The default dataset: what most people come for.
const FIRST_DATASET = 'adjusted-prices';
export const field = 'h-9 rounded-lg border border-slate-300 bg-white px-2 text-sm outline-none focus:border-teal-500 focus:ring-2 focus:ring-teal-500/20 dark:border-slate-700 dark:bg-slate-950';
const linkButton = 'text-xs font-semibold text-teal-700 dark:text-teal-400';

const yearsBefore = (day: string, years: number) => {
    const date = new Date(`${day}T00:00:00Z`);
    date.setUTCFullYear(date.getUTCFullYear() - years);
    date.setUTCDate(date.getUTCDate() + 1);
    return date.toISOString().slice(0, 10);
};

export function Row({ title, children }: { title: string; children: ReactNode }) {
    return (
        <div className="grid gap-2 px-4 py-4 sm:px-5 md:grid-cols-[130px_minmax(0,1fr)] md:gap-5">
            <h2 className="text-sm font-semibold md:pt-1.5">{title}</h2>
            <div className="min-w-0">{children}</div>
        </div>
    );
}

/** Market data as one compact query form: dataset, period, symbols, variables, file. */
export default function MarketDownloads({ lang, tickers, owner }: { lang: Lang; tickers: Ticker[]; owner?: Owner }) {
    const copy = localizedCopy[lang].components_Downloads_MarketDownloads;
    const locale = locales[lang];
    const [catalog, setCatalog] = useState<Dataset[]>([]);
    const [datasetId, setDatasetId] = useState(FIRST_DATASET);
    const [from, setFrom] = useState('');
    const [to, setTo] = useState('');
    const [customDates, setCustomDates] = useState(false);
    const [year, setYear] = useState(0);
    const [query, setQuery] = useState('');
    const [everySymbol, setEverySymbol] = useState(Boolean(owner));
    const [skipped, setSkipped] = useState<string[]>([]);
    const [format, setFormat] = useState<Format>('csv');
    const [labelLang, setLabelLang] = useState<string>(dataLang(lang));
    const [csvLabels, setCsvLabels] = useState('');
    const [shape, setShape] = useState('wide');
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
    const macro = dataset.id === 'macro-prices';
    const wide = macro && format !== 'xlsx' && shape === 'wide';
    // Macro tables have a column per indicator or period, so there are no variables to choose.
    const asTable = macro && (format === 'xlsx' || wide);
    const chosen = asTable ? columns : columns.filter(column => !skipped.includes(column));
    const symbols = splitSymbols(query);
    const needSymbols = dataset.require_symbols && !owner;
    const all = everySymbol && !needSymbols;
    const picked = groups.find(group => group.symbols.join(', ') === query);
    const byYear = format === 'xlsx' && dataset.dated && !macro && !owner;
    const lastYear = Number(dataset.last_date?.slice(0, 4));
    const firstYear = Number(dataset.first_date?.slice(0, 4));
    // A year that has just begun holds almost nothing yet, so the one before is the better start.
    const usualYear = new Date(Date.parse(dataset.last_date ?? '') - 60 * 86_400_000).getFullYear();
    const excelYear = Math.min(Math.max(year || usualYear, firstYear), lastYear);
    const period = byYear ? String(excelYear) : !dataset.dated ? copy.snapshot
        : !from && !to ? copy.allDates : `${from ? showDate(from) : '…'} – ${to ? showDate(to) : '…'}`;
    const missingSymbols = dataset.symbols && !all && !symbols.length;
    // Every symbol: judge by the size of the last year, as earlier years hold fewer rows.
    const end = to || dataset.last_date || '';
    const years = byYear ? 1 : from ? Math.max(0, (Date.parse(end) - Date.parse(from)) / 86_400_000 + 1) / 365 : Infinity;
    const estimate = !dataset.symbols || all ? Math.min(dataset.rows ?? 0, years === Infinity ? Infinity : Math.round((dataset.rows_last_year ?? 0) * years)) : 0;
    const tooMany = !owner && estimate > MAX_ROWS;
    const ready = dataset.available && !missingSymbols && (owner || symbols.length <= 50) && chosen.length > 0 && !tooMany && !(from && to && from > to);

    const choose = (id: string) => {
        setDatasetId(id); setFrom(''); setTo(''); setCustomDates(false); setYear(0);
        const next = catalog.find(item => item.id === id);
        setQuery(next ? symbolGroups(next, lang)[0]?.symbols.join(', ') ?? '' : '');
        // Small datasets fit in one file, so nobody has to list symbols first.
        setEverySymbol(Boolean(owner) || (next?.rows ?? Infinity) <= MAX_ROWS);
        setSkipped([]); setMessage('');
    };
    const chooseGroup = (id: string) => {
        setEverySymbol(id === 'all');
        setQuery(groups.find(group => group.id === id)?.symbols.join(', ') ?? '');
    };
    const toggle = (column: string) => setSkipped(value => value.includes(column) ? value.filter(item => item !== column) : [...value, column]);

    async function download() {
        if (!dataset || !ready || busy) return;
        const params = new URLSearchParams({ dataset: dataset.id, format, layout: 'standard' });
        const labels = format === 'csv' ? csvLabels : labelLang;
        if (labels) params.set('label_lang', labels);
        if (wide) params.set('shape', 'wide');
        if (chosen.length < columns.length) params.set('columns', chosen.join(','));
        if (byYear) {
            params.set('from', `${excelYear}-01-01`);
            params.set('to', `${excelYear}-12-31`);
        } else if (dataset.dated) {
            if (from) params.set('from', from);
            if (to) params.set('to', to);
        }
        if (dataset.symbols && !all) params.set('symbols', symbols.join(','));
        if (owner) return owner.onExport(Object.fromEntries(params));
        const controller = new AbortController();
        request.current = controller;
        setBusy(true);
        setMessage('');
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
    const symbolText = all ? copy.everything : picked ? picked.name : symbols.length > 3 ? `${symbols.length} ${copy.symbolCount}` : symbols.join(', ');
    const problem = tooMany ? copy.tooMany.replace('{count}', estimate.toLocaleString(locale)) : missingSymbols ? copy.noSymbols : !chosen.length ? copy.noVariables : '';
    return (
        <div className="divide-y divide-slate-200 rounded-xl border border-slate-200 bg-white dark:divide-slate-800 dark:border-slate-800 dark:bg-slate-900">
            <fieldset disabled={busy} onChange={() => setMessage('')} onClick={() => setMessage('')} className="min-w-0 divide-y divide-slate-200 dark:divide-slate-800">
                <Row title={copy.dataset}>
                    <select aria-label={copy.dataset} className={`${field} w-full max-w-md`} value={datasetId} onChange={event => choose(event.target.value)}>
                        {datasetGroups(catalog, lang).map(group => (
                            <optgroup key={group.name} label={group.name}>
                                {group.items.map(item => <option key={item.id} value={item.id} disabled={!item.available}>{datasetShortName(item, lang)}{item.available ? '' : ` (${copy.unavailable})`}</option>)}
                            </optgroup>
                        ))}
                    </select>
                    <p className="mt-2 text-sm text-slate-500">{datasetSummary(dataset, lang)}</p>
                    {datasetNote(dataset, lang) && <details key={datasetId} className="mt-1 max-w-3xl text-xs text-slate-500">
                        <summary className={`w-fit cursor-pointer ${linkButton}`}>{copy.note}</summary>
                        <p className="mt-1">{datasetNote(dataset, lang)}</p>
                    </details>}
                </Row>
                {dataset.dated && <Row title={copy.dates}>
                    {byYear ? <div className="flex flex-wrap items-center gap-3">
                        <select aria-label={copy.excelYear} className={`${field} w-28`} value={excelYear} onChange={event => setYear(+event.target.value)}>
                            {Array.from({ length: lastYear - firstYear + 1 }, (_, index) => lastYear - index).map(value => <option key={value}>{value}</option>)}
                        </select>
                        <span className="text-xs text-slate-500">{copy.excelYearNote}</span>
                    </div> : <div className="flex flex-wrap items-center gap-2">
                        <select aria-label={copy.dates} className={`${field} w-full max-w-md`} value={customDates ? 'custom' : from} onChange={event => {
                            const custom = event.target.value === 'custom';
                            setCustomDates(custom); setTo('');
                            if (!custom) setFrom(event.target.value);
                        }}>
                            {ranges.map(([label, start]) => <option key={label} value={start}>{label}</option>)}
                            <option value="custom">{copy.customDates}</option>
                        </select>
                        {customDates && <span className="flex items-center gap-2">
                            <input type="date" aria-label={copy.from} className={field} value={from} min={dataset.first_date ?? undefined} max={to || dataset.last_date || undefined} onChange={event => setFrom(event.target.value)} />
                            –
                            <input type="date" aria-label={copy.to} className={field} value={to} min={from || dataset.first_date || undefined} max={dataset.last_date ?? undefined} onChange={event => setTo(event.target.value)} />
                        </span>}
                    </div>}
                    {!byYear && dataset.first_date && dataset.last_date && <p className="mt-2 text-xs text-slate-500">{copy.available.replace('{first}', showDate(dataset.first_date)).replace('{last}', showDate(dataset.last_date))}</p>}
                </Row>}
                {dataset.symbols && <Row title={copy.symbols}>
                    <div className="flex flex-wrap items-start gap-3">
                        {groups.length > 0 ? <select aria-label={copy.symbols} className={`${field} w-full max-w-md`} value={all ? 'all' : picked?.id ?? 'pick'} onChange={event => chooseGroup(event.target.value)}>
                            {symbolSections(groups, lang).map(section => <optgroup key={section.name} label={section.name}>
                                {section.groups.map(group => <option key={group.id} value={group.id}>{group.name} ({group.symbols.length})</option>)}
                            </optgroup>)}
                            <option value="pick">{copy.pick}</option>
                            <option value="all">{copy.everything}</option>
                        </select> : !needSymbols && <SegmentedControl ariaLabel={copy.symbols} value={all ? 'all' : 'pick'} onChange={value => setEverySymbol(value === 'all')}
                            options={[{ id: 'pick', label: copy.pick }, { id: 'all', label: copy.everything }]} />}
                        {!all && !picked && <div className="min-w-[240px] max-w-xl flex-1"><SymbolPicker value={query} onChange={setQuery} options={options} label={copy.symbols} hint={owner?.symbolHint ?? copy.symbolHint} unlimited={Boolean(owner)} unknownText={copy.unknown} /></div>}
                    </div>
                </Row>}
                {!asTable && <Row title={copy.variables}>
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
                </Row>}
                <Row title={copy.output}>
                    <div className="flex flex-wrap items-start gap-x-5 gap-y-3">
                        <SegmentedControl ariaLabel={copy.output} value={format} onChange={setFormat}
                            options={[{ id: 'csv', label: 'CSV', hint: copy.csv }, { id: 'xlsx', label: 'Excel', hint: macro ? copy.xlsxTable : owner?.excelHint ?? copy.xlsx }, { id: 'dta', label: 'Stata', hint: copy.dta }]} />
                        {macro && format !== 'xlsx' && <label className="flex flex-wrap items-center gap-2 text-sm font-medium">
                            {copy.shape}
                            <select className={field} value={shape} onChange={event => setShape(event.target.value)}>
                                <option value="wide">{copy.wide}</option>
                                <option value="long">{copy.long}</option>
                            </select>
                        </label>}
                        <LabelLanguage market lang={lang} format={format} value={format === 'csv' ? csvLabels : labelLang} onChange={format === 'csv' ? setCsvLabels : setLabelLang} />
                    </div>
                </Row>
            </fieldset>
            <div className="flex flex-wrap items-center justify-between gap-3 rounded-b-xl bg-slate-50 px-4 py-3 dark:bg-slate-950 sm:px-5">
                <div className="min-w-0 flex-1 text-sm">
                    {problem ? <p role="status" className="text-amber-700 dark:text-amber-300">{problem}</p>
                        : <p className="text-slate-500">{[datasetShortName(dataset, lang), period, ...(dataset.symbols ? [symbolText] : [])].join(' · ')}</p>}
                    {message && <p role="status" aria-live="polite" className="mt-1 font-medium">{message}</p>}
                </div>
                <button type="button" onClick={download} disabled={!ready || busy}
                    className="w-full rounded-lg bg-teal-700 px-6 py-2.5 text-sm font-bold text-white disabled:opacity-50 sm:w-auto">{busy ? copy.preparing : copy.download}</button>
            </div>
        </div>
    );
}
