'use client';


import PageHeader from '@/components/layout/PageHeader';
import PageTabs from '@/components/ui/PageTabs';
import { DataTable, TableTitle } from '@/components/ui/DataTable';
import LabelLanguage from '@/components/Downloads/LabelLanguage';
import { localizedCopy } from '@/lib/i18n/copy';
import { apiFetch } from '@/lib/api/fetch';

import { apiUrl, resolveApiLink } from '@/lib/api/core';

import { ChangeEvent, useEffect, useMemo, useRef, useState } from 'react';
import { useLanguage } from '@/contexts/LanguageContext';
import FullPacks, { ExportStatus, type Pack } from '@/components/Downloads/FullPacks';
import { downloadExport, ExportError, type ExportProgress } from '@/lib/exportJob';
import MarketDownloads from '@/components/Downloads/MarketDownloads';
import { currentExchange } from '@/lib/market/exchange';
import { useHnxPhase } from '@/lib/market/useHnxPhase';
import { translations } from '@/lib/i18n/translations';
import SegmentedControl from '@/components/ui/SegmentedControl';

type Scope = 'ticker' | 'industry' | 'market';
type ExportFormat = 'csv' | 'xlsx' | 'dta';
type PeriodKind = 'year' | 'quarter' | 'all';
type Status = 'idle' | 'loading' | 'done' | 'error';
type Ticker = { symbol: string; name: string; en_name?: string; sector?: string; exchange?: string };
type TableId = 'income_statement' | 'balance_sheet' | 'cash_flow' | 'note';
type DataTableId = TableId | 'stock_metrics' | 'stock_metrics_history';
type DownloadTab = 'variables' | 'manuals' | 'faqs' | 'datasets';
type FieldCodeSection = 'INCOME_STATEMENT' | 'BALANCE_SHEET' | 'CASH_FLOW' | 'NOTE';
type FieldCode = { field: string; level?: number; titleVi?: string; titleEn?: string; fullTitleVi?: string; fullTitleEn?: string };
type FieldCodeMap = Partial<Record<FieldCodeSection, FieldCode[]>>;

const EXCHANGES = ['HOSE', 'HNX', 'UPCOM'];
const TABLE_IDS: TableId[] = ['income_statement', 'balance_sheet', 'cash_flow', 'note'];
// Vietcap's own workbooks: every statement, year and quarter since 2018, Vietnamese labels.
const VIETCAP_FROM_YEAR = 2018;
const TABLES: Array<{ id: DataTableId; vi: string[]; en: string[] }> = [
    ...TABLE_IDS.map((id) => ({ id, vi: translations.vi.downloads.dataTables[id], en: translations.en.downloads.dataTables[id] })),
    { id: 'stock_metrics', vi: [...localizedCopy.vi.app_lang_downloads_page.stockMetrics], en: [...localizedCopy.en.app_lang_downloads_page.stockMetrics] },
    { id: 'stock_metrics_history', vi: [...localizedCopy.vi.app_lang_downloads_page.stockMetricsHistory], en: [...localizedCopy.en.app_lang_downloads_page.stockMetricsHistory] },
];
const TAB_IDS: DownloadTab[] = ['variables', 'manuals', 'faqs', 'datasets'];

const FIELD_SECTIONS: Array<{ id: FieldCodeSection; tableId: TableId }> = [
    { id: 'INCOME_STATEMENT', tableId: 'income_statement' },
    { id: 'BALANCE_SHEET', tableId: 'balance_sheet' },
    { id: 'CASH_FLOW', tableId: 'cash_flow' },
    { id: 'NOTE', tableId: 'note' },
];

function Step({ n, title, children }: { n: number; title: string; children: React.ReactNode }) {
    return <section className="rounded-xl border border-slate-200 bg-white dark:border-slate-800 dark:bg-slate-900"><div className="flex items-center gap-3 border-b border-slate-200 px-5 py-4 dark:border-slate-800"><span className="flex h-7 w-7 items-center justify-center rounded-full bg-teal-700 text-xs font-bold text-white">{n}</span><TableTitle as="h2">{title}</TableTitle></div><div className="p-5">{children}</div></section>;
}

export default function DownloadsPage() {
    const { lang } = useLanguage();
    const c = translations[lang].downloads;
    const currentYear = new Date().getFullYear();
    // Earliest verified local data is 2000; refresh from the export database.
    const [firstYear, setFirstYear] = useState(2000);
    const years = useMemo(() => Array.from({ length: currentYear - firstYear + 1 }, (_, i) => currentYear - i), [currentYear, firstYear]);
    const [tickers, setTickers] = useState<Ticker[]>([]);
    const [scope, setScope] = useState<Scope>('ticker');
    const [query, setQuery] = useState('');
    const [showSuggestions, setShowSuggestions] = useState(false);
    const [selectedExchanges, setExchanges] = useState<string[]>(EXCHANGES);
    const hnx = useHnxPhase();
    const exchangeOptions = hnx === 'merged' ? EXCHANGES.filter((item) => item !== 'HNX') : EXCHANGES;
    const exchanges = useMemo(() => selectedExchanges.filter((item) => hnx !== 'merged' || item !== 'HNX'), [selectedExchanges, hnx]);
    const [sector, setSector] = useState('');
    const [selectedFromYear, setFromYear] = useState(VIETCAP_FROM_YEAR);
    const fromYear = Math.max(selectedFromYear, firstYear);
    const [toYear, setToYear] = useState(currentYear);
    const [fromQuarter, setFromQuarter] = useState(1);
    const [toQuarter, setToQuarter] = useState(4);
    const [periodKind, setPeriodKind] = useState<PeriodKind>('all');
    const [labelLang, setLabelLang] = useState<string>(lang);
    const [format, setFormat] = useState<ExportFormat>('xlsx');
    const [selectedTables, setSelectedTables] = useState<DataTableId[]>(TABLE_IDS);
    const [status, setStatus] = useState<Status>('idle');
    const [originalStatus, setOriginalStatus] = useState<Status>('idle');
    const [excelLayout, setExcelLayout] = useState<'files' | 'table'>('files');
    const [packs, setPacks] = useState<Pack[]>([]);
    const [progress, setProgress] = useState<ExportProgress | null>(null);
    const leaving = useRef<AbortController | null>(null);
    const [message, setMessage] = useState('');
    const [activeTab, setActiveTab] = useState<DownloadTab | null>(null);
    const [downloadKind, setDownloadKind] = useState<'financials' | 'market'>('financials');
    const [fieldCodes, setFieldCodes] = useState<FieldCodeMap>({});
    const [fieldSection, setFieldSection] = useState<FieldCodeSection>('INCOME_STATEMENT');
    const fieldCodesLoading = activeTab === 'variables' && fieldCodes[fieldSection] === undefined;

    useEffect(() => {
        const controller = new AbortController();
        void apiFetch(apiUrl('/financials/years'), { signal: controller.signal })
            .then((response) => { if (!response.ok) throw new Error(); return response.json() as Promise<{ first_year: number }>; })
            .then(({ first_year }) => {
                if (Number.isInteger(first_year) && first_year > 0 && first_year <= currentYear) {
                    setFirstYear(first_year);
                }
            })
            .catch(() => { /* Keep the verified historical range when unavailable. */ });
        return () => controller.abort();
    }, [currentYear]);

    useEffect(() => {
        const controller = new AbortController();
        void apiFetch(apiUrl(`/exports/packs?label_lang=${lang}`), { signal: controller.signal, cache: 'no-store' })
            .then(async (response) => { if (response.ok) setPacks(await response.json() as Pack[]); })
            .catch(() => { /* The form still works. */ });
        return () => controller.abort();
    }, [lang]);

    useEffect(() => {
        const controller = new AbortController();
        leaving.current = controller;
        return () => controller.abort();
    }, []);

    useEffect(() => { void (async () => {
        try {
            const response = await apiFetch(apiUrl('/tickers'), { cache: 'force-cache' });
            if (!response.ok) throw new Error();
            const data = await response.json() as { tickers?: Ticker[] } | Ticker[];
            setTickers(Array.isArray(data) ? data : data.tickers ?? []);
        } catch {
            try {
                const response = await apiFetch('/ticker_data.json', { cache: 'force-cache' });
                setTickers(((await response.json()) as { tickers?: Ticker[] }).tickers ?? []);
            } catch { setMessage(c.errorTickers); }
        }
    })(); }, [c.errorTickers]);

    useEffect(() => {
        if (!fieldCodesLoading) return;
        let cancelled = false;
        void apiFetch(apiUrl(`/financials/fields?compact=1&section=${fieldSection}`), { cache: 'force-cache' })
            .then((response) => { if (!response.ok) throw new Error(); return response.json() as Promise<FieldCodeMap>; })
            .then(data => { if (!cancelled) setFieldCodes(previous => ({ ...previous, ...data })); })
            .catch(() => { if (!cancelled) setFieldCodes(previous => ({ ...previous, [fieldSection]: [] })); });
        return () => { cancelled = true; };
    }, [fieldCodesLoading, fieldSection]);

    const sectors = useMemo(() => Array.from(new Set(tickers.map((ticker) => ticker.sector).filter(Boolean) as string[])).sort((a, b) => a.localeCompare(b, 'vi')), [tickers]);
    const symbols = query.split(/[\s,]+/).map((value) => value.trim().toUpperCase()).filter(Boolean);
    const activeTickerQuery = query.split(/[\s,]+/).at(-1)?.trim().toUpperCase() ?? '';
    const suggestions = useMemo(() => {
        if (!showSuggestions || scope !== 'ticker' || !activeTickerQuery) return [];
        return tickers.filter((ticker) => ticker.symbol.startsWith(activeTickerQuery) || ticker.name?.toUpperCase().includes(activeTickerQuery) || ticker.en_name?.toUpperCase().includes(activeTickerQuery)).slice(0, 8).map((ticker) => lang === 'en' ? { ...ticker, name: ticker.en_name || ticker.name } : ticker);
    }, [activeTickerQuery, lang, scope, showSuggestions, tickers]);
    const originalSymbols = useMemo(() => {
        if (scope === 'ticker') return symbols;
        return tickers
            .filter((ticker) => exchanges.includes(currentExchange(ticker.exchange, hnx)))
            .filter((ticker) => scope !== 'industry' || ticker.sector === sector)
            .map((ticker) => ticker.symbol);
    }, [exchanges, hnx, scope, sector, symbols, tickers]);
    const scopeText = scope === 'ticker' ? (symbols.length > 1 ? `${symbols.length} ${c.tickers}` : symbols[0] || c.noTicker) : scope === 'industry' ? sector || c.noSector : c.allMarket;
    const canDownload = selectedTables.length > 0 && fromYear <= toYear && (scope !== 'ticker' || symbols.length > 0) && (scope !== 'industry' || !!sector) && (scope === 'ticker' || exchanges.length > 0);
    const manyExcel = format === 'xlsx' && originalSymbols.length > 1;
    // The whole default selection is what Vietcap's files hold; anything else comes from our own data.
    const useVietcap = format === 'xlsx' && labelLang === 'vi' && periodKind === 'all'
        && fromYear === VIETCAP_FROM_YEAR && toYear === currentYear
        && selectedTables.length === TABLE_IDS.length && TABLE_IDS.every((id) => selectedTables.includes(id))
        && (!manyExcel || excelLayout === 'files');
    const vietcapUpdated = packs.find((pack) => pack.kind === 'archive')?.updated;
    const sourceText = !useVietcap ? c.sourceOwn : vietcapUpdated
        ? `${c.sourceVietcap} (${c.packs.updated} ${new Date(vietcapUpdated * 1000).toLocaleDateString(translations[lang].overview.locale)})` : c.sourceVietcap;
    // Name every exchange when all are chosen, so the request matches the ready-made pack.
    const exchangeList = (exchanges.length === exchangeOptions.length ? EXCHANGES : exchanges).join(',');
    const params = () => {
        const result = new URLSearchParams({ scope, from_year: `${fromYear}`, to_year: `${toYear}`, period_kind: periodKind, label_lang: labelLang, format, tables: selectedTables.join(',') });
        if (scope === 'ticker') result.set('tickers', symbols.join(',')); else result.set('exchanges', exchangeList);
        if (scope === 'industry') result.set('sectors', sector);
        if (periodKind === 'quarter') { result.set('from_quarter', `${fromQuarter}`); result.set('to_quarter', `${toQuarter}`); }
        if (manyExcel && excelLayout === 'files') result.set('delivery', 'zip');
        return result;
    };
    const originalParams = () => {
        const result = new URLSearchParams({ scope });
        if (scope === 'ticker') result.set('tickers', originalSymbols.join(','));
        else result.set('exchanges', exchangeList);
        if (scope === 'industry') result.set('sectors', sector);
        return result;
    };
    const selectTicker = (ticker: Ticker) => { setQuery((value) => `${value.replace(/[^\s,]*$/, '')}${ticker.symbol} `); setShowSuggestions(false); };
    const toggleTable = (id: DataTableId) => setSelectedTables((value) => value.includes(id) ? value.filter((item) => item !== id) : [...value, id]);

    const downloadVietcap = async (signal: AbortSignal) => {
        if (originalSymbols.length !== 1) return downloadExport('archive', originalParams(), signal, setProgress);
        const response = await apiFetch(apiUrl(`/stocks/${encodeURIComponent(originalSymbols[0])}/workbook`), { signal });
        const data = await response.json().catch(() => ({})) as { success?: boolean; url?: string };
        if (!data.success || !data.url) throw new ExportError(response.status);
        window.location.href = resolveApiLink(data.url);
    };
    const prepare = async (task: (signal: AbortSignal) => Promise<unknown>, update: (value: Status) => void, errorText: string) => {
        const signal = leaving.current?.signal;
        if (!signal) return;
        update('loading'); setMessage(''); setProgress(null);
        try {
            await task(signal);
            update('done'); window.setTimeout(() => update('idle'), 2500);
        } catch (error) {
            if (signal.aborted) return;
            update('error');
            const status = error instanceof ExportError ? error.status : 0;
            setMessage(status === 429 ? c.errorLimit : status === 503 ? c.errorBusy : status === 400 ? c.errorEmpty : errorText);
        }
    };
    const downloadOwn = (signal: AbortSignal) => downloadExport('financials', params(), signal, setProgress);
    const download = () => {
        if (!canDownload) return;
        void prepare((signal) => useVietcap
            ? downloadVietcap(signal).catch((error) => {
                // Vietcap has no file for a newly listed ticker.
                if (error instanceof ExportError && error.status === 404) return downloadOwn(signal);
                throw error;
            })
            : downloadOwn(signal), setStatus, c.errorFile);
    };
    const quickRanges = [{ from: VIETCAP_FROM_YEAR, label: c.sinceYear.replace('{year}', String(VIETCAP_FROM_YEAR)) }].concat([3, 5, 10].map((count) => ({ from: Math.max(firstYear, currentYear - count + 1), label: c.lastYears.replace('{count}', String(count)) })),
        { from: firstYear, label: c.allYears });
    const upload = async (event: ChangeEvent<HTMLInputElement>) => { const file = event.target.files?.[0]; if (!file) return; setScope('ticker'); setShowSuggestions(false); setQuery((await file.text()).replace(/[^a-zA-Z0-9,\s]/g, ' ').replace(/\s+/g, ' ').trim().toUpperCase()); event.target.value = ''; };
    const downloadOriginal = () => {
        if (originalSymbols.length) void prepare(downloadVietcap, setOriginalStatus, c.errorOriginal);
    };

    return <div className="min-h-screen text-slate-900 dark:text-slate-100"><div className="page-shell space-y-4">
        <PageHeader title={c.title.split(' ')[0]} accent={c.title.split(' ').slice(1).join(' ')} color="teal" subtitle={c.intro}>
            <PageTabs name="downloads" color="teal" ariaLabel={localizedCopy[lang].app_lang_downloads_page.downloadCategory}
                value={downloadKind} onChange={setDownloadKind}
                tabs={[
                    { id: 'financials', label: localizedCopy[lang].app_lang_downloads_page.financialReportsMetrics },
                    { id: 'market', label: localizedCopy[lang].app_lang_downloads_page.marketData },
                ]} />
        </PageHeader>
        {downloadKind === 'financials' && <div role="tabpanel" id="downloads-panel-financials" aria-labelledby="downloads-tab-financials" className="grid gap-5 lg:grid-cols-[minmax(0,1fr)_300px]"><div className="min-w-0 space-y-4">
            <FullPacks lang={lang} packs={packs} />
            <Step n={1} title={c.time}><div className="grid grid-cols-3 gap-2 sm:gap-4"><label className="flex min-w-0 flex-col gap-2 text-xs font-medium text-slate-600 dark:text-slate-300 sm:text-sm">{c.type}<select className="h-10 w-full min-w-0 rounded-lg border border-slate-300 bg-white px-2 text-sm text-slate-900 outline-none focus:border-teal-500 focus:ring-2 focus:ring-teal-500/20 dark:border-slate-700 dark:bg-slate-950 dark:text-slate-100 sm:px-3" value={periodKind} onChange={(event) => setPeriodKind(event.target.value as PeriodKind)}><option value="year">{c.year}</option><option value="quarter">{c.quarter}</option><option value="all">{c.all}</option></select></label><label className="flex min-w-0 flex-col gap-2 text-xs font-medium text-slate-600 dark:text-slate-300 sm:text-sm">{c.from}<select className="h-10 w-full min-w-0 rounded-lg border border-slate-300 bg-white px-2 text-sm text-slate-900 outline-none focus:border-teal-500 focus:ring-2 focus:ring-teal-500/20 dark:border-slate-700 dark:bg-slate-950 dark:text-slate-100 sm:px-3" value={fromYear} onChange={(event) => setFromYear(+event.target.value)}>{years.map((year) => <option key={year}>{year}</option>)}</select></label><label className="flex min-w-0 flex-col gap-2 text-xs font-medium text-slate-600 dark:text-slate-300 sm:text-sm">{c.to}<select className="h-10 w-full min-w-0 rounded-lg border border-slate-300 bg-white px-2 text-sm text-slate-900 outline-none focus:border-teal-500 focus:ring-2 focus:ring-teal-500/20 dark:border-slate-700 dark:bg-slate-950 dark:text-slate-100 sm:px-3" value={toYear} onChange={(event) => setToYear(+event.target.value)}>{years.map((year) => <option key={year}>{year}</option>)}</select></label>{periodKind === 'quarter' && <><label className="flex min-w-0 flex-col gap-2 text-xs font-medium text-slate-600 dark:text-slate-300 sm:text-sm">{c.fromQ}<select className="h-10 w-full min-w-0 rounded-lg border border-slate-300 bg-white px-2 text-sm text-slate-900 outline-none focus:border-teal-500 focus:ring-2 focus:ring-teal-500/20 dark:border-slate-700 dark:bg-slate-950 dark:text-slate-100 sm:px-3" value={fromQuarter} onChange={(event) => setFromQuarter(+event.target.value)}>{[1, 2, 3, 4].map((quarter) => <option key={quarter} value={quarter}>Q{quarter}</option>)}</select></label><label className="flex min-w-0 flex-col gap-2 text-xs font-medium text-slate-600 dark:text-slate-300 sm:text-sm">{c.toQ}<select className="h-10 w-full min-w-0 rounded-lg border border-slate-300 bg-white px-2 text-sm text-slate-900 outline-none focus:border-teal-500 focus:ring-2 focus:ring-teal-500/20 dark:border-slate-700 dark:bg-slate-950 dark:text-slate-100 sm:px-3" value={toQuarter} onChange={(event) => setToQuarter(+event.target.value)}>{[1, 2, 3, 4].map((quarter) => <option key={quarter} value={quarter}>Q{quarter}</option>)}</select></label></>}</div>
                <div className="mt-4 flex flex-wrap gap-2">
                    {quickRanges.map((range) => {
                        const active = fromYear === range.from && toYear === currentYear;
                        return (
                            <button key={range.label} type="button" aria-pressed={active}
                                onClick={() => { setFromYear(range.from); setToYear(currentYear); }}
                                className={`rounded-lg border px-3 py-1.5 text-xs font-medium ${active ? 'border-teal-500 bg-teal-50 text-teal-800 dark:bg-teal-950/40 dark:text-teal-200' : 'border-slate-200 text-slate-600 hover:border-teal-500 dark:border-slate-700 dark:text-slate-300'}`}>
                                {range.label}
                            </button>
                        );
                    })}
                </div></Step>
            <Step n={2} title={c.scope}>
                <SegmentedControl ariaLabel={c.scope} value={scope} onChange={(id) => { setScope(id); setShowSuggestions(false); }} options={[{ id: 'ticker', label: c.ticker }, { id: 'industry', label: c.industry }, { id: 'market', label: c.market }]} />
                {scope === 'ticker' ? <div className="mt-5 grid gap-4 md:grid-cols-[minmax(0,1fr)_220px]"><label className="relative block text-sm font-semibold text-slate-800 dark:text-slate-200"><span className="mb-2 block">{c.symbol}</span><input value={query} onFocus={() => setShowSuggestions(true)} onKeyDown={(event) => { if (event.key === 'Escape') setShowSuggestions(false); }} onChange={(event) => { setQuery(event.target.value.toUpperCase()); setShowSuggestions(true); }} placeholder={c.symbolHint} className="w-full rounded-lg border border-slate-300 bg-white px-3 py-3 text-sm font-normal text-slate-900 outline-none transition focus:border-teal-500 focus:ring-2 focus:ring-teal-500/20 dark:border-slate-700 dark:bg-slate-950 dark:text-slate-100" />{suggestions.length > 0 && <div className="absolute z-10 mt-1 w-full overflow-hidden rounded-lg border border-slate-200 bg-white shadow-lg dark:border-slate-700 dark:bg-slate-900">{suggestions.map((ticker) => <button key={ticker.symbol} type="button" onMouseDown={(event) => event.preventDefault()} onClick={() => selectTicker(ticker)} className="flex w-full gap-3 px-3 py-2 text-left hover:bg-slate-50 dark:hover:bg-slate-800"><b>{ticker.symbol}</b><span className="truncate text-xs text-slate-500">{ticker.name}</span></button>)}</div>}</label><label className="flex cursor-pointer items-end"><span className="w-full rounded-lg border border-dashed border-slate-300 px-4 py-3 text-center text-sm font-semibold text-slate-600 transition hover:border-teal-500 hover:text-teal-700 dark:border-slate-700 dark:text-slate-300 dark:hover:text-teal-300">{c.upload}<input type="file" accept=".txt,text/plain" onChange={upload} className="sr-only" /></span></label></div> : <div className={`mt-5 grid gap-4 ${scope === 'industry' ? 'md:grid-cols-2' : ''}`}><fieldset><legend className="text-sm font-medium">{c.exchange}</legend><div className="mt-2 flex flex-wrap gap-2">{exchangeOptions.map((exchange) => <button key={exchange} type="button" aria-pressed={exchanges.includes(exchange)} onClick={() => setExchanges((value) => value.includes(exchange) ? value.filter((item) => item !== exchange) : [...value, exchange])} className={`rounded-lg border px-4 py-2 text-sm font-semibold transition ${exchanges.includes(exchange) ? 'border-teal-600 bg-teal-50 text-teal-700 dark:bg-teal-950/30 dark:text-teal-300' : 'border-slate-200 text-slate-600 hover:border-teal-400 dark:border-slate-700 dark:text-slate-300'}`}>{exchange}</button>)}</div></fieldset>{scope === 'industry' && <label className="flex min-w-0 flex-col gap-2 self-end text-sm font-medium">
                    {c.sector}
                    <select value={sector} onChange={(event) => setSector(event.target.value)}
                        className="h-10 w-full min-w-0 rounded-lg border border-slate-300 bg-white px-3 text-base font-normal text-slate-900 outline-none focus:border-teal-500 focus:ring-2 focus:ring-teal-500/20 sm:text-sm dark:border-slate-700 dark:bg-slate-950 dark:text-slate-100"><option value="">{c.chooseSector}</option>{sectors.map((item) => <option key={item}>{item}</option>)}</select></label>}</div>}
            </Step>
            <section className="divide-y divide-slate-200 rounded-xl border border-slate-200 bg-white dark:divide-slate-800 dark:border-slate-800 dark:bg-slate-900">
                <details className="px-4 sm:px-5">
                    <summary className="cursor-pointer py-4 text-sm font-semibold marker:text-teal-600">
                        {c.data} <span className="ml-2 text-teal-700 dark:text-teal-400">{selectedTables.length}/{TABLES.length}</span>
                    </summary>
                    <p className="mb-4 text-sm text-slate-500">{c.dataHint}</p><div className="grid gap-3 sm:grid-cols-2">{TABLES.map((table) => <label key={table.id} className={`flex cursor-pointer gap-3 rounded-xl border p-4 ${selectedTables.includes(table.id) ? 'border-teal-500 bg-teal-50/60 dark:bg-teal-950/20' : 'border-slate-200 dark:border-slate-700'}`}><input type="checkbox" checked={selectedTables.includes(table.id)} onChange={() => toggleTable(table.id)} className="mt-1 accent-teal-600" /><span><b>{table[lang][0]}</b><small className="mt-1 block text-slate-500">{table[lang][1]}</small></span></label>)}</div><button onClick={() => setSelectedTables(selectedTables.length === TABLES.length ? [] : TABLES.map((table) => table.id))} className="my-4 text-xs font-semibold text-teal-700 dark:text-teal-400">{selectedTables.length === TABLES.length ? c.clear : c.select}</button>
                </details>
                <details className="px-4 pb-0 open:pb-4 sm:px-5">
                    <summary className="cursor-pointer py-4 text-sm font-semibold marker:text-teal-600">
                        {c.output} <span className="ml-2 text-teal-700 dark:text-teal-400">
                            {{ csv: 'CSV / ZIP', xlsx: 'Excel', dta: 'Stata' }[format]} · {labelLang.toUpperCase()}
                        </span>
                    </summary>
                <div className="mb-4">
                    <LabelLanguage lang={lang} format={format} value={labelLang} onChange={setLabelLang} />
                </div>
                <div className="grid gap-3 sm:grid-cols-3">
                    {([
                        ['csv', 'CSV / ZIP', c.csv],
                        ['xlsx', 'Excel (.xlsx)', c.xlsx],
                        ['dta', 'Stata (.dta)', lang === 'vi'
                            ? 'Mỗi bảng là một tệp .dta chứa tất cả mã có dữ liệu. Chọn nhiều bảng để tải chung trong ZIP.'
                            : 'One .dta file per table with all tickers that have data. Multiple tables download together in a ZIP.'],
                    ] as const).map(([value, label, description]) => (
                        <label key={value} className="cursor-pointer rounded-xl border p-4">
                            <input name="financial-format" type="radio" className="mr-2 accent-teal-600"
                                checked={format === value} onChange={() => setFormat(value)} />
                            <b>{label}</b>
                            <small className="mt-2 block text-slate-500">{description}</small>
                        </label>
                    ))}
                </div>
                {manyExcel && <fieldset className="mt-4 text-sm">
                    <legend className="font-medium">{c.excelLayout}</legend>
                    {(['files', 'table'] as const).map((id) => (
                        <label key={id} className="mt-2 flex cursor-pointer items-start gap-2">
                            <input name="excel-layout" type="radio" className="mt-1 accent-teal-600" checked={excelLayout === id} onChange={() => setExcelLayout(id)} />
                            <span>{c.excelLayouts[id][0]} <small className="block text-slate-500">{c.excelLayouts[id][1]}</small></span>
                        </label>
                    ))}
                </fieldset>}
                </details>
                <div className="flex flex-wrap items-center justify-between gap-3 rounded-b-xl bg-slate-50 p-4 dark:bg-slate-950"><span className="text-sm text-slate-500">{scopeText} · {fromYear}–{toYear} · {selectedTables.length} {c.tables}<small className="mt-1 block">{sourceText}</small></span><button onClick={download} disabled={!canDownload || status === 'loading' || originalStatus === 'loading'} className="rounded-lg bg-teal-700 w-full px-6 py-3 text-sm font-bold text-white disabled:opacity-50 sm:w-auto">{status === 'loading' ? <ExportStatus lang={lang} progress={progress} /> : status === 'done' ? `✓ ${c.done}` : `↓ ${c.create}`}</button></div>{(status === 'loading' || originalStatus === 'loading') && progress && <p role="status" className="p-4 text-sm text-slate-500">{c.keepOpen}</p>}{message && <p role="alert" className="p-4 text-sm text-rose-600">{message}</p>}
            </section>
        </div><aside className="h-fit space-y-4 lg:sticky lg:top-28"><section className="rounded-xl border border-slate-200 p-5 dark:border-slate-800"><p className="text-xs font-bold uppercase tracking-wider text-slate-400">{c.summary}</p><dl className="mt-4 space-y-3 text-sm"><div className="flex justify-between gap-3"><dt className="text-slate-500">{c.scope}</dt><dd className="text-right font-semibold">{scopeText}</dd></div><div className="flex justify-between"><dt className="text-slate-500">{c.period}</dt><dd>{fromYear}–{toYear}</dd></div><div className="flex justify-between"><dt className="text-slate-500">{c.tables}</dt><dd>{selectedTables.length}/{TABLES.length}</dd></div></dl></section>{!useVietcap && <section className="rounded-xl border border-slate-200 p-5 dark:border-slate-800"><b>{c.original}</b><p className="mt-2 text-xs leading-5 text-slate-500">{c.originalHint}</p><button onClick={downloadOriginal} disabled={!originalSymbols.length || originalStatus === 'loading' || status === 'loading'} className="mt-4 w-full rounded-lg border border-teal-500 px-3 py-2.5 text-sm font-semibold text-teal-700 disabled:opacity-50 dark:text-teal-300">{originalStatus === 'loading' ? <ExportStatus lang={lang} progress={progress} /> : originalSymbols.length > 1 ? c.many : c.one}</button></section>}</aside></div>}
        {downloadKind === 'market' && <div role="tabpanel" id="downloads-panel-market" aria-labelledby="downloads-tab-market"><MarketDownloads lang={lang} /></div>}
        <div className="divide-y divide-slate-200 rounded-xl border border-slate-200 bg-white dark:divide-slate-800 dark:border-slate-800 dark:bg-slate-900">
            {TAB_IDS.map((id) => (
                <div key={id}>
                    <button type="button" aria-expanded={activeTab === id}
                        onClick={() => setActiveTab(activeTab === id ? null : id)}
                        className="flex w-full items-center justify-between gap-3 px-5 py-3 text-left text-sm font-medium hover:text-teal-700 dark:hover:text-teal-300">
                        {c.tabs[id]}
                        <span aria-hidden="true" className="text-lg text-teal-700 dark:text-teal-300">{activeTab === id ? '−' : '+'}</span>
                    </button>
                    {activeTab === id && <>
                        {id === 'variables' && <><ExportSchema lang={lang} /><VariablesReference title={c.tabs.variables} lang={lang} fieldCodes={fieldCodes} loading={fieldCodesLoading} selectedSection={fieldSection} onSelectSection={setFieldSection} /></>}
                        {id === 'manuals' && <Reference title={c.tabs.manuals}><div className="grid gap-4 md:grid-cols-3">{c.guides.map(([title, description]) => <div key={title} className="rounded-xl bg-slate-50 p-4 dark:bg-slate-950"><b>{title}</b><p className="mt-2 text-sm text-slate-500">{description}</p></div>)}</div></Reference>}
                        {id === 'faqs' && <Reference title={c.tabs.faqs}>{c.faqItems.map(([question, answer]) => <details key={question} className="border-b border-slate-100 py-3 dark:border-slate-800"><summary className="cursor-pointer font-semibold">{question}</summary><p className="mt-2 text-sm text-slate-500">{answer}</p></details>)}</Reference>}
                        {id === 'datasets' && <Reference title={c.tabs.datasets}><div className="grid gap-3 sm:grid-cols-2">{TABLES.map((table) => <div key={table.id} className="rounded-xl border border-slate-200 p-4 dark:border-slate-800"><b>{table[lang][0]}</b><p className="mt-1 font-sans text-xs text-teal-700 dark:text-teal-400">{table.id}</p><p className="mt-3 text-sm text-slate-500">{table[lang][1]}</p></div>)}</div></Reference>}
                    </>}
                </div>
            ))}
        </div>
        <p className="text-xs leading-relaxed text-slate-500 dark:text-slate-400">{localizedCopy[lang].app_lang_downloads_page.stockMetricSourceVietcapWithSSI}</p>
    </div></div>;
}

function ExportSchema({ lang }: { lang: 'vi' | 'en' }) {
    const copy = lang === 'vi'
        ? {
            title: 'Cấu trúc dữ liệu tải xuống',
            headers: ['Dataset / sheet', 'Tên cột', 'Kiểu dữ liệu', 'Ý nghĩa', 'Đơn vị & kỳ'],
            rows: [
                ['Báo cáo tài chính', 'Năm / Quý', 'integer', 'Các cột dữ liệu là từng kỳ báo cáo; tên dòng là chỉ tiêu BCTC.', 'VND; năm, quý hoặc cả hai'],
                ['Stock Metrics', 'ticker, pe, pb, roe, roa, ...', 'string / float', 'Snapshot chỉ số mới nhất của mã tại thời điểm xuất file.', 'x hoặc %; TTM / mới nhất'],
                ['Stock Metrics History', 'ticker, year_report, quarter_report, pe, pb, roe, roa, ...', 'string / integer / float', 'Chuỗi lịch sử chỉ số theo kỳ, phù hợp để so sánh xu hướng.', 'x hoặc %; quý 1–4, năm = 5'],
                ['Thuyết minh', 'field_code, field_name_en, value', 'string / float', 'Các khoản thuyết minh có giá trị, xuất dạng danh sách thay vì ma trận.', 'VND; theo kỳ báo cáo'],
            ],
        }
        : {
            title: 'Download data schema',
            headers: ['Dataset / sheet', 'Columns', 'Data type', 'Meaning', 'Unit & period'],
            rows: [
                ['Financial statements', 'Year / Quarter', 'integer', 'Each data column is a reporting period; rows are financial-statement items.', 'VND; annual, quarterly, or both'],
                ['Stock Metrics', 'ticker, pe, pb, roe, roa, ...', 'string / float', 'Latest metric snapshot for the ticker at export time.', 'x or %; TTM / latest'],
                ['Stock Metrics History', 'ticker, year_report, quarter_report, pe, pb, roe, roa, ...', 'string / integer / float', 'Historical metric series for trend analysis.', 'x or %; quarter 1–4, annual = 5'],
                ['Notes', 'field_code, field_name_en, value', 'string / float', 'Non-empty note items, exported as a list rather than a matrix.', 'VND; reporting period'],
            ],
        };
    return <Reference title={copy.title}><div className="overflow-x-auto"><DataTable className="min-w-[760px] border-collapse text-left"><thead><tr>{copy.headers.map((header) => <th key={header}>{header}</th>)}</tr></thead><tbody>{copy.rows.map((row) => <tr key={row[0]} className="border-b border-slate-100 align-top dark:border-slate-800">{row.map((value, index) => <td key={index}>{index === 1 ? <code className="text-xs text-teal-700 dark:text-teal-300">{value}</code> : value}</td>)}</tr>)}</tbody></DataTable></div></Reference>;
}

function VariablesReference({ title, lang, fieldCodes, loading, selectedSection, onSelectSection }: { title: string; lang: 'vi' | 'en'; fieldCodes: FieldCodeMap; loading: boolean; selectedSection: FieldCodeSection; onSelectSection: (section: FieldCodeSection) => void }) {
    const fields = fieldCodes[selectedSection] ?? [];
    return <Reference title={title}><div className="border-b border-slate-200 dark:border-slate-800"><div className="flex overflow-x-auto" role="tablist" aria-label={title}>{FIELD_SECTIONS.map((section) => { const table = TABLES.find((item) => item.id === section.tableId)!; return <button key={section.id} type="button" role="tab" aria-selected={selectedSection === section.id} onClick={() => onSelectSection(section.id)} className={`whitespace-nowrap border-b-2 px-4 py-3 text-sm font-semibold ${selectedSection === section.id ? 'border-teal-600 text-teal-700 dark:text-teal-300' : 'border-transparent text-slate-500 hover:text-slate-900 dark:text-slate-400'}`}>{table[lang][0]}</button>; })}</div></div>{loading && <p className="py-6 text-sm text-slate-500">{localizedCopy[lang].app_lang_downloads_page.loadingFieldCatalog}</p>}{!loading && fields.length === 0 && <p className="py-6 text-sm text-slate-500">{localizedCopy[lang].app_lang_downloads_page.theFieldCatalogIsUnavailable}</p>}{!loading && fields.length > 0 && <div className="divide-y divide-slate-100 dark:divide-slate-800">{fields.map((field) => { const primary = lang === 'vi' ? field.fullTitleVi || field.titleVi : field.fullTitleEn || field.titleEn; const secondary = lang === 'vi' ? field.fullTitleEn || field.titleEn : field.fullTitleVi || field.titleVi; const indent = Math.min(Math.max((field.level ?? 1) - 1, 0), 3) * 16; return <div key={field.field} className="grid gap-1 py-3 sm:grid-cols-[minmax(150px,220px)_minmax(0,1fr)] sm:gap-4" style={{ paddingInlineStart: indent }}><code className="self-start rounded bg-teal-50 px-2 py-1 text-xs font-semibold text-teal-800 dark:bg-teal-950/40 dark:text-teal-300">{field.field}</code><div><p className="text-sm font-medium">{primary || field.field}</p>{secondary && secondary !== primary && <p className="mt-1 text-xs text-slate-500">{secondary}</p>}</div></div>; })}</div>}</Reference>;
}

function Reference({ title, children }: { title: string; children: React.ReactNode }) {
    return <section className="rounded-xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900 md:p-7"><TableTitle as="h2">{title}</TableTitle><div className="mt-5">{children}</div></section>;
}
