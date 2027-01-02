'use client';

import { useMemo, useState } from 'react';
import { field, Row } from '@/components/Downloads/MarketDownloads';
import LabelLanguage from '@/components/Downloads/LabelLanguage';
import SymbolPicker, { splitSymbols } from '@/components/Downloads/SymbolPicker';
import SegmentedControl from '@/components/ui/SegmentedControl';
import { localizedCopy } from '@/lib/i18n/copy';
import { dataLang } from '@/lib/i18n/localePath';
import { type Lang, translations } from '@/lib/i18n/translations';
import { useHnxPhase } from '@/lib/market/useHnxPhase';
import { sectorFolders } from '@/lib/stock/sectors';
import type { Format } from './api';
import type { Copy } from './copy';

export type Ticker = { symbol: string; name: string; en_name?: string; sector?: string; exchange?: string };

const FIRST_YEAR = 2000;
const STATEMENTS = ['income_statement', 'balance_sheet', 'cash_flow', 'note'] as const;
const TABLES = [...STATEMENTS, 'stock_metrics', 'stock_metrics_history'] as const;

/** Financial statements of any number of companies and years in one file. */
export default function Financials({ lang, copy, tickers, onExport }: {
    lang: Lang; copy: Copy; tickers: Ticker[]; onExport: (params: Record<string, string>) => void;
}) {
    const words = translations[lang].downloads;
    const more = localizedCopy[lang].app_lang_downloads_page;
    const market = localizedCopy[lang].components_Downloads_MarketDownloads;
    const thisYear = new Date().getFullYear();
    const years = Array.from({ length: thisYear - FIRST_YEAR + 1 }, (_, index) => String(thisYear - index));
    const [scope, setScope] = useState('all');
    const [symbols, setSymbols] = useState('');
    const [period, setPeriod] = useState('all');
    const [from, setFrom] = useState(String(FIRST_YEAR));
    const [to, setTo] = useState(String(thisYear));
    const [skipped, setSkipped] = useState<string[]>([]);
    const [format, setFormat] = useState<Format>('xlsx');
    const [layout, setLayout] = useState('table');
    const [labels, setLabels] = useState<string>(dataLang(lang));
    const exchanges = useHnxPhase() === 'merged' ? ['HOSE', 'UPCOM'] : ['HOSE', 'HNX', 'UPCOM'];
    const sectors = useMemo(() => sectorFolders([...new Set(tickers.flatMap(item => item.sector || []))], lang), [tickers, lang]);
    const options = useMemo(() => tickers.map(item => ({ symbol: item.symbol, name: (lang !== 'vi' && item.en_name) || item.name })), [tickers, lang]);

    const title = (id: typeof TABLES[number]) => (id === 'stock_metrics' ? more.stockMetrics
        : id === 'stock_metrics_history' ? more.stockMetricsHistory : words.dataTables[id])[0];
    const picked = splitSymbols(symbols);
    const tables = TABLES.filter(id => !skipped.includes(id));
    const problem = scope === 'pick' && !picked.length ? market.noSymbols : !tables.length ? market.noVariables : from > to ? copy.wrongYears : '';

    function download() {
        const params: Record<string, string> = {
            format, tables: tables.join(','), from_year: from, to_year: to, period_kind: period, label_lang: labels, scope: 'market',
        };
        if (scope === 'pick') Object.assign(params, { scope: 'ticker', tickers: picked.join(',') });
        else if (scope.startsWith('sector:')) Object.assign(params, { scope: 'industry', sectors: scope.slice(7) });
        else if (scope !== 'all') params.exchanges = scope;
        if (format === 'xlsx' && layout === 'files') params.delivery = 'zip';
        onExport(params);
    }

    return <div className="divide-y divide-slate-200 rounded-xl border border-slate-200 bg-white dark:divide-slate-800 dark:border-slate-800 dark:bg-slate-900">
        <Row title={words.scope}>
            <select aria-label={words.scope} className={`${field} w-full max-w-md`} value={scope} onChange={event => setScope(event.target.value)}>
                <option value="all">{copy.everyCompany}</option>
                <option value="pick">{market.pick}</option>
                <optgroup label={copy.exchange}>{exchanges.map(item => <option key={item}>{item}</option>)}</optgroup>
                {sectors.map(folder => <optgroup key={folder.name} label={`${words.sector}: ${folder.name}`}>
                    {folder.sectors.map(item => <option key={item.id} value={`sector:${item.id}`}>{item.name}</option>)}
                </optgroup>)}
            </select>
            {scope === 'all' && <p className="mt-2 text-xs text-slate-500">{copy.everyCompanyNote}</p>}
            {scope === 'pick' && <div className="mt-3 max-w-xl"><SymbolPicker unlimited value={symbols} onChange={setSymbols} options={options}
                label={market.symbols} hint={copy.symbolHint} unknownText={market.unknown} /></div>}
        </Row>
        <Row title={market.dates}>
            <div className="flex flex-wrap items-center gap-2">
                <select aria-label={words.type} className={field} value={period} onChange={event => setPeriod(event.target.value)}>
                    {Object.entries(copy.periods).map(([id, text]) => <option key={id} value={id}>{text}</option>)}
                </select>
                <select aria-label={market.from} className={field} value={from} onChange={event => setFrom(event.target.value)}>{years.map(year => <option key={year}>{year}</option>)}</select>
                –
                <select aria-label={market.to} className={field} value={to} onChange={event => setTo(event.target.value)}>{years.map(year => <option key={year}>{year}</option>)}</select>
            </div>
        </Row>
        <Row title={words.data}>
            <div className="grid gap-x-5 gap-y-1.5 sm:grid-cols-2 lg:grid-cols-3">
                {TABLES.map(id => <label key={id} className="flex min-w-0 cursor-pointer items-start gap-2 text-sm">
                    <input type="checkbox" className="mt-1 shrink-0 accent-teal-600" checked={!skipped.includes(id)}
                        onChange={() => setSkipped(old => old.includes(id) ? old.filter(item => item !== id) : [...old, id])} />
                    <span className="min-w-0">{title(id)}</span>
                </label>)}
            </div>
        </Row>
        <Row title={market.output}>
            <div className="flex flex-wrap items-start gap-x-5 gap-y-3">
                <SegmentedControl ariaLabel={market.output} value={format} onChange={setFormat}
                    options={[{ id: 'csv', label: 'CSV', hint: market.csv }, { id: 'xlsx', label: 'Excel', hint: copy.excelHint }, { id: 'dta', label: 'Stata', hint: market.dta }]} />
                {format === 'xlsx' && <label className="flex flex-wrap items-center gap-2 text-sm font-medium">{market.shape}
                    <select className={field} value={layout} onChange={event => setLayout(event.target.value)}>
                        <option value="table">{copy.oneWorkbook}</option>
                        <option value="files">{copy.workbookEach}</option>
                    </select>
                </label>}
                <LabelLanguage market={format !== 'csv'} lang={lang} format={format} value={labels} onChange={setLabels} />
            </div>
        </Row>
        <div className="flex flex-wrap items-center justify-between gap-3 rounded-b-xl bg-slate-50 px-4 py-3 dark:bg-slate-950 sm:px-5">
            <p role="status" className="min-w-0 flex-1 text-sm text-amber-700 dark:text-amber-300">{problem}</p>
            <button type="button" onClick={download} disabled={Boolean(problem)}
                className="w-full rounded-lg bg-teal-700 px-6 py-2.5 text-sm font-bold text-white disabled:opacity-50 sm:w-auto">{market.download}</button>
        </div>
    </div>;
}
