'use client';


import { dataLang } from '@/lib/i18n/localePath';
import LabelLanguage from '@/components/Downloads/LabelLanguage';
import { localizedCopy } from '@/lib/i18n/copy';
import { apiFetch } from '@/lib/api/fetch';

import { apiUrl } from '@/lib/api/core';
import { downloadExport, ExportError } from '@/lib/exportJob';
import type { Lang } from '@/lib/i18n/translations';
import { translations } from '@/lib/i18n/translations';

import { FormEvent, useEffect, useRef, useState } from 'react';

type Dataset = {
    id: string;
    name: { vi: string; en: string };
    note: { vi: string; en: string };
    available: boolean;
    dated: boolean;
    symbols: boolean;
    require_symbols: boolean;
    source: string;
    columns: string[];
    standard_columns?: string[];
};

// The catalogue API names its datasets in Vietnamese and English only.
const NAMES_CN: Record<string, string> = {
    'index-valuations': 'VNINDEX 估值与价格', 'index-prices': '市场指数历史', 'stock-prices': '股票价格（未复权）', 'adjusted-prices': '股票价格（复权）', 'daily-ratios': '股票每日 P/E、P/B',
    companies: '公司与行业名录', 'hose-boards': 'HOSE 板块分类（PRIME / STANDARD）', screener: '选股器最新快照', 'foreign-flow': '外资分钟级交易', 'macro-prices': '越南宏观与国际价格',
    'news-events': '公司新闻与事件', 'fund-nav': '基金净值历史', 'market-breadth': 'EMA50 以上市场广度',
};
const NOTES_CN: Record<string, string> = {
    'hose-boards': '所有在 HOSE 上市的股票；筛选 board = PRIME 即为主板（Prime Board）。',
    'stock-prices': 'Vietcap 原始 OHLC，可能与图表上的复权价格不同。保留来源单位；空白单元格表示数据缺失。',
    'adjusted-prices': '已按拆股和分红复权，与图表一致。每周六早上更新。每次新的复权都会改变历史价格，请重新下载完整序列，不要与旧文件拼接。',
    'macro-prices': 'ECONOMICS:... 代码为 TradingView 经济指标；其他代码为 Yahoo Finance 价格/汇率。单位因代码而异。',
};
const datasetName = (item: Dataset, lang: Lang) => (lang === 'cn' && NAMES_CN[item.id]) || item.name[dataLang(lang)];
const datasetNote = (item: Dataset, lang: Lang) => lang !== 'cn' ? item.note[lang]
    : NOTES_CN[item.id] ?? (NAMES_CN[item.id] ? '保留来源的原始数值和单位；空白单元格表示数据缺失。' : item.note.en);

// Excel history is exported one year at a time; the oldest series starts in 1960.
const CURRENT_YEAR = new Date().getFullYear();
const EXCEL_YEARS = Array.from({ length: CURRENT_YEAR - 1960 + 1 }, (_, index) => CURRENT_YEAR - index);

export default function MarketDownloads({ lang }: { lang: Lang }) {
    const copy = localizedCopy[lang].components_Downloads_MarketDownloads;
    const [catalog, setCatalog] = useState<Dataset[]>([]);
    const [datasetId, setDatasetId] = useState('index-valuations');
    const [from, setFrom] = useState('');
    const [to, setTo] = useState('');
    const [symbols, setSymbols] = useState('');
    const [labelLang, setLabelLang] = useState<string>(dataLang(lang));
    const [format, setFormat] = useState('csv');
    const [csvLabels, setCsvLabels] = useState('');
    const [excelYear, setExcelYear] = useState(() => new Date(Date.now() - 14 * 86_400_000).getFullYear()); // early January still has no data
    const [standard, setStandard] = useState(true);
    const [busy, setBusy] = useState(false);
    const [message, setMessage] = useState('');
    const [failed, setFailed] = useState(false);
    const [retry, setRetry] = useState(0);
    const requestRef = useRef<AbortController | null>(null);
    const dataset = catalog.find(item => item.id === datasetId);
    const byYear = format === 'xlsx' && Boolean(dataset?.dated);
    const useStandard = standard && Boolean(dataset?.standard_columns);
    const columns = useStandard ? dataset?.standard_columns : dataset?.columns;
    const inputClass = 'mt-2 h-10 w-full rounded-lg border border-slate-300 bg-white px-3 text-sm dark:border-slate-700 dark:bg-slate-950';

    useEffect(() => {
        const controller = new AbortController();
        apiFetch(apiUrl('/exports/catalog'), { signal: controller.signal, cache: 'no-store' })
            .then(async response => {
                if (!response.ok) throw new Error();
                const payload = await response.json() as { datasets: Dataset[] };
                if (controller.signal.aborted) return;
                setCatalog(payload.datasets);
                setDatasetId(payload.datasets.find(item => item.available)?.id ?? 'index-valuations');
                setFailed(false);
            })
            .catch(() => { if (!controller.signal.aborted) setFailed(true); });
        return () => controller.abort();
    }, [retry]);
    useEffect(() => () => requestRef.current?.abort(), []);

    async function download(event: FormEvent) {
        event.preventDefault();
        if (!dataset?.available || busy) return;
        const controller = new AbortController();
        requestRef.current = controller;
        setBusy(true);
        setMessage('');
        const params = new URLSearchParams({ dataset: dataset.id, format });
        const labels = format === 'csv' ? csvLabels : labelLang;
        if (labels) params.set('label_lang', labels);
        if (useStandard) params.set('layout', 'standard');
        if (byYear) {
            params.set('from', `${excelYear}-01-01`);
            params.set('to', `${excelYear}-12-31`);
        } else if (dataset.dated) {
            if (from) params.set('from', from);
            if (to) params.set('to', to);
        }
        if (dataset.symbols && symbols.trim()) params.set('symbols', symbols.trim().toUpperCase());
        try {
            const { rows: count } = await downloadExport('market', params, controller.signal);
            setMessage(count ? copy.downloadedRows.replace('{count}', count.toLocaleString(translations[lang].overview.locale)) : copy.downloadedDataset);
        } catch (error) {
            if (controller.signal.aborted) return;
            const errors: Record<number, string> = { 400: copy.badFilters, 404: copy.noMatch, 413: copy.tooLarge, 429: copy.limit };
            setMessage(errors[error instanceof ExportError ? error.status : 0] ?? copy.downloadUnavailablePleaseTryAgain);
        } finally {
            if (!controller.signal.aborted) setBusy(false);
        }
    }

    return <section className="rounded-xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900 md:p-7">
        <h2 className="text-xl font-bold">{copy.marketData}</h2>
        <p className="mt-2 text-sm text-slate-500">{copy.downloadPricesValuationsCompaniesFundsAnd}</p>
        {failed ? <p role="alert" className="mt-4 text-sm text-rose-600">{copy.couldNotLoadTheCatalog} <button type="button" className="underline" onClick={() => setRetry(value => value + 1)}>{copy.retry}</button></p> : !catalog.length ? <p role="status" className="mt-4 text-sm text-slate-500">{copy.loadingDatasets}</p> : <form onSubmit={download} className="mt-5 space-y-5">
            <fieldset disabled={busy} className="space-y-5 disabled:opacity-70">
                <div className="grid gap-4 md:grid-cols-[minmax(0,1fr)_180px]">
                    <label className="text-sm font-medium">{copy.dataset}<select className={inputClass} value={datasetId} onChange={event => { setDatasetId(event.target.value); setSymbols(''); setMessage(''); }}>
                        {catalog.map(item => <option key={item.id} value={item.id} disabled={!item.available}>{datasetName(item, lang)}{item.available ? '' : (copy.unavailable)}</option>)}
                    </select></label>
                    <label className="text-sm font-medium">{copy.format}<select className={inputClass} value={format} onChange={event => setFormat(event.target.value)}><option value="csv">CSV (UTF-8)</option><option value="xlsx">Excel (.xlsx)</option><option value="dta">Stata (.dta)</option></select></label>
                </div>
                <LabelLanguage market lang={lang} format={format} value={format === 'csv' ? csvLabels : labelLang}
                    onChange={value => { (format === 'csv' ? setCsvLabels : setLabelLang)(value); setMessage(''); }} />
                {dataset?.standard_columns && <label className="block text-sm font-medium">
                    {copy.layout}
                    <select className={inputClass} value={standard ? 'standard' : 'raw'} onChange={event => { setStandard(event.target.value === 'standard'); setMessage(''); }}>
                        <option value="standard">{copy.standard}</option>
                        <option value="raw">{copy.raw}</option>
                    </select>
                </label>}
                {byYear && <label className="block text-sm font-medium">{copy.excelYear}
                    <select className={inputClass} value={excelYear} onChange={event => { setExcelYear(+event.target.value); setMessage(''); }}>
                        {EXCEL_YEARS.map(year => <option key={year} value={year}>{year}</option>)}
                    </select>
                    <span className="mt-2 block text-xs font-normal text-slate-500">{copy.excelYearNote}</span>
                </label>}
                {dataset?.dated && !byYear && <div className="grid gap-4 sm:grid-cols-2">
                    <label className="text-sm font-medium">{copy.from}<input type="date" className={inputClass} value={from} max={to || undefined} onChange={event => setFrom(event.target.value)} /></label>
                    <label className="text-sm font-medium">{copy.to}<input type="date" className={inputClass} value={to} min={from || undefined} onChange={event => setTo(event.target.value)} /></label>
                </div>}
                {dataset?.symbols && <label className="block text-sm font-medium">{copy.symbolsSeparatedByCommas}{dataset.require_symbols ? ' *' : (copy.blankForAll)}
                    <input className={inputClass} value={symbols} required={dataset.require_symbols} maxLength={1300} placeholder={dataset.id === 'index-prices' ? 'VNINDEX, VN30, HNXIndex' : dataset.id === 'fund-nav' ? 'DCDS, VESAF' : dataset.id === 'macro-prices' ? '^GSPC, GC=F, CL=F' : 'FPT, VCB, HPG'} onChange={event => setSymbols(event.target.value)} />
                </label>}
                {dataset && <div className="rounded-lg bg-slate-50 p-4 text-sm dark:bg-slate-950">
                    <p><b>{copy.source}</b>{dataset.source}</p>
                    <p className="mt-1 text-slate-500">{useStandard
                        ? copy.standardNote
                        : datasetNote(dataset, lang)} {byYear ? '' : dataset.dated ? (copy.leaveDatesBlankForAllAvailable) : (copy.latestSnapshotNotAHistoricalSeries)}</p>
                    {useStandard && dataset.id === 'stock-prices' && <p className="mt-1">
                        {copy.unadjusted}
                    </p>}
                    {useStandard && ['macro-prices', 'hose-boards', 'adjusted-prices'].includes(dataset.id) && <p>{datasetNote(dataset, lang)}</p>}
                    <details className="mt-3"><summary className="cursor-pointer font-medium">{copy.exportedColumns}</summary><p className="mt-2 break-words font-mono text-xs text-slate-500">{columns?.join(', ')}</p></details>
                </div>}
                <div className="flex flex-wrap items-center gap-4">
                    <button type="submit" disabled={!dataset?.available} className="rounded-lg bg-blue-600 px-5 py-3 text-sm font-semibold text-white disabled:opacity-50">{busy ? (copy.preparing) : (copy.downloadMarketData)}</button>
                    <p className="text-xs text-slate-500">{copy.upTo100000RowsPer}</p>
                </div>
            </fieldset>
            {message && <p role="status" className="text-sm" aria-live="polite">{message}</p>}
        </form>}
    </section>;
}
