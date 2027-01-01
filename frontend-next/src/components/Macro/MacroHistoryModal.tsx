'use client';


import { DataTable, TableTitle } from '@/components/ui/DataTable';
import { localizedCopy } from '@/lib/i18n/copy';
import { apiFetch } from '@/lib/api/fetch';

import { useEffect, useMemo, useState, type ReactNode } from 'react';
import { Dialog, DialogPanel } from '@tremor/react';
import { RiCloseLine, RiDownloadLine } from '@remixicon/react';
import { API } from '@/lib/api';
import { useLanguage } from '@/contexts/LanguageContext';
import Pagination from '@/components/ui/Pagination';
import SegmentedControl from '@/components/ui/SegmentedControl';
import MacroSeriesChart from './MacroSeriesChart';
import { macroDate, normalizeMacroPoints, type MacroPoint } from './macroData';

export interface MacroSeries {
    symbol: string;
    title: string;
    unit: string;
    source?: string;
    observations?: MacroPoint[];
    formatValue: (value: number) => string;
    formatAxis?: (value: number) => string;
    // Express raw observations in the unit shown in the table and CSV.
    valueScale?: number;
    defaultDays?: number;
}

const COPY = {
    vi: { detail: 'Lịch sử dữ liệu', chart: 'Biểu đồ', table: 'Bảng dữ liệu', range: 'Khoảng thời gian', all: 'Tất cả', csv: 'Tải CSV', csvShort: 'CSV', date: 'Thời gian', value: 'Giá trị', change: 'Thay đổi so với kỳ trước', loading: 'Đang tải dữ liệu…', empty: 'Không có dữ liệu trong khoảng thời gian này.', failed: 'Không tải được dữ liệu. Vui lòng thử lại.', retry: 'Thử lại', latest: 'Giá trị cuối kỳ', lowest: 'Thấp nhất', highest: 'Cao nhất', points: 'mốc dữ liệu', source: 'Nguồn', close: 'Đóng', year: 'năm', available: 'Dữ liệu hiện có' },
    en: { detail: 'Data history', chart: 'Chart', table: 'Data table', range: 'Time range', all: 'All', csv: 'Download CSV', csvShort: 'CSV', date: 'Date', value: 'Value', change: 'Change vs. previous observation', loading: 'Loading data…', empty: 'No data in this date range.', failed: 'Unable to load data. Please try again.', retry: 'Retry', latest: 'Last value', lowest: 'Lowest', highest: 'Highest', points: 'observations', source: 'Source', close: 'Close', year: 'years', available: 'Available data' },
    cn: { detail: '历史数据', chart: '图表', table: '数据表', range: '时间范围', all: '全部', csv: '下载 CSV', csvShort: 'CSV', date: '日期', value: '数值', change: '较上期变动', loading: '正在加载数据…', empty: '该时间范围内没有数据。', failed: '无法加载数据，请重试。', retry: '重试', latest: '期末值', lowest: '最低', highest: '最高', points: '个数据点', source: '来源', close: '关闭', year: '年', available: '可用数据' },
};
const RANGES = ['365', '1095', '1825', '0'] as const;
type MacroPreview = {
    value: string;
    period: string;
    comparison: ReactNode;
    chart: ReactNode;
};
const PAGE_SIZE = 25;

function rangeStart(end: string, days: number) {
    const date = new Date(`${end}T00:00:00Z`);
    date.setUTCDate(date.getUTCDate() - days);
    return date.toISOString().slice(0, 10);
}

function csvCell(value: string | number) { return `"${String(value).replaceAll('"', '""')}"`; }

export default function MacroHistoryModal({ series, onClose, preview }: { series: MacroSeries; onClose: () => void; preview?: MacroPreview }) {
    const { lang } = useLanguage();
    const c = COPY[lang];
    const [opener] = useState(() => document.activeElement instanceof HTMLElement ? document.activeElement : null);
    function close() {
        onClose();
        requestAnimationFrame(() => { if (opener?.isConnected) opener.focus({ preventScroll: true }); });
    }
    const [points, setPoints] = useState<MacroPoint[]>(() => normalizeMacroPoints(series.observations ?? []));
    const [loading, setLoading] = useState(!series.observations);
    const [error, setError] = useState(false);
    const [attempt, setAttempt] = useState(0);
    const [range, setRange] = useState(() => preview ? 0 : (series.defaultDays ?? 1825) <= 365 ? 365 : 1825);
    const [view, setView] = useState<'preview' | 'chart' | 'table'>(preview ? 'preview' : 'chart');
    const [page, setPage] = useState(1);

    useEffect(() => {
        if (series.observations) return;
        const controller = new AbortController();
        async function load() {
            try {
                const response = await apiFetch(API.MACRO_HISTORY_FULL(series.symbol), { signal: controller.signal });
                if (!response.ok) throw new Error('History request failed');
                const data: unknown = await response.json();
                if (!Array.isArray(data)) throw new Error('Invalid history response');
                const history = normalizeMacroPoints(data.filter((point): point is MacroPoint =>
                    point !== null && typeof point === 'object' && typeof point.date === 'string' && typeof point.close === 'number'));
                if (controller.signal.aborted) return;
                setPoints(history);
                setLoading(false);
            } catch {
                if (!controller.signal.aborted) { setError(true); setLoading(false); }
            }
        }
        load();
        return () => controller.abort();
    }, [series.symbol, series.observations, attempt]);

    const filtered = useMemo(() => {
        const end = points.at(-1)?.date;
        if (!end || range === 0) return points;
        const from = rangeStart(end, range);
        return points.filter(point => point.date >= from);
    }, [points, range]);
    const rows = useMemo(() => filtered.map((point, index) => ({ ...point, change: index ? point.close - filtered[index - 1].close : null })).reverse(), [filtered]);
    const totalPages = Math.max(1, Math.ceil(rows.length / PAGE_SIZE));
    const currentPage = Math.min(page, totalPages);
    const stats = useMemo(() => {
        if (!filtered.length) return null;
        let low = Infinity;
        let high = -Infinity;
        for (const point of filtered) { low = Math.min(low, point.close); high = Math.max(high, point.close); }
        return { latest: filtered.at(-1)!, low, high };
    }, [filtered]);
    const overview = view === 'preview' ? preview : undefined;
    const rangeLabel = (days: number) => days === 0 ? c.all : `${days / 365}Y`;
    const controlsDisabled = loading || error || !points.length;

    function selectRange(days: number) {
        setRange(days);
        setPage(1);
    }

    function download() {
        const header = [c.date, c.value, localizedCopy[lang].components_Macro_MacroHistoryModal.unit, localizedCopy[lang].components_Macro_MacroHistoryModal.indicator, ...(series.source ? [c.source] : [])];
        const csv = '\uFEFF' + [header.map(csvCell).join(','), ...filtered.map(point =>
            [point.date, point.close / (series.valueScale ?? 1), series.unit, series.title, ...(series.source ? [series.source] : [])].map(csvCell).join(','))].join('\r\n');
        const url = URL.createObjectURL(new Blob([csv], { type: 'text/csv;charset=utf-8;' }));
        const link = document.createElement('a');
        link.href = url; link.download = `${series.symbol.replace(/[^a-zA-Z0-9_-]/g, '_')}_${filtered[0].date}_${filtered.at(-1)!.date}.csv`;
        document.body.appendChild(link); link.click(); link.remove();
        setTimeout(() => URL.revokeObjectURL(url), 1000);
    }

    return <Dialog open onClose={close} className="fixed inset-0 z-[100]" aria-label={series.title}>
        <DialogPanel className="w-full max-w-5xl overflow-hidden rounded-xl bg-white p-0 text-slate-900 ring-1 ring-slate-200 dark:bg-slate-900 dark:text-slate-100 dark:ring-slate-800">
            <div className="flex items-start justify-between gap-3 border-b border-slate-100 px-4 py-3 dark:border-slate-800 sm:px-6 sm:py-4">
                <div className="min-w-0">
                    <TableTitle as="h2" id="macro-history-title">{series.title}</TableTitle>
                    <p className="mt-0.5 truncate text-xs text-slate-500 dark:text-slate-400">{series.unit}</p>
                </div>
                <div className="flex shrink-0 items-center gap-1">
                    <button type="button" onClick={download} disabled={loading || error || !filtered.length} aria-label={c.csv} title={c.csv}
                        className="inline-flex h-9 items-center gap-1.5 rounded-lg border border-slate-200 px-2.5 text-sm font-medium text-slate-700 hover:bg-slate-50 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-blue-500 disabled:cursor-not-allowed disabled:opacity-40 dark:border-slate-700 dark:text-slate-200 dark:hover:bg-slate-800">
                        <RiDownloadLine className="h-4 w-4" aria-hidden="true" /><span>{c.csvShort}</span>
                    </button>
                    <button type="button" onClick={close} aria-label={c.close} className="flex h-9 w-9 items-center justify-center rounded-lg text-slate-500 hover:bg-slate-100 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-blue-500 dark:hover:bg-slate-800"><RiCloseLine className="h-5 w-5" /></button>
                </div>
            </div>
            <div className="max-h-[78dvh] space-y-3 overflow-y-auto p-4 max-[360px]:px-2 sm:space-y-4 sm:p-6">
                <div className={`flex flex-wrap items-center justify-between gap-1 ${controlsDisabled ? 'pointer-events-none opacity-40' : ''}`}>
                    <SegmentedControl<'preview' | 'chart' | 'table'>
                        className="[&_button]:max-[360px]:px-1 [&_button]:min-[360px]:max-sm:px-2 [&_button]:max-sm:text-xs"
                        ariaLabel={c.detail}
                        value={view}
                        onChange={setView}
                        options={[
                            ...(preview ? [{ id: 'preview' as const, label: lang === 'vi' ? 'Tổng quan' : lang === 'cn' ? '概览' : 'Overview' }] : []),
                            { id: 'chart', label: c.chart },
                            { id: 'table', label: c.table },
                        ]}
                    />
                    {view !== 'preview' && <select
                        className="ml-auto h-9 rounded-lg bg-slate-100 px-1 text-xs font-medium text-slate-700 sm:px-2 dark:bg-slate-800 dark:text-slate-200"
                        aria-label={c.range}
                        disabled={controlsDisabled}
                        value={range}
                        onChange={event => selectRange(Number(event.target.value))}
                    >
                        {RANGES.map(id => <option key={id} value={id}>{rangeLabel(Number(id))}</option>)}
                    </select>}
                </div>
                {stats && <div className="flex flex-wrap items-end justify-between gap-x-4 gap-y-1">
                    <div>
                        <p className="text-2xl font-bold tabular-nums tracking-tight sm:text-3xl">{overview?.value ?? series.formatValue(stats.latest.close)}</p>
                        <p className="text-xs text-slate-500 dark:text-slate-400">{overview?.period ?? `${c.latest} · ${macroDate(stats.latest.date, lang)}`}</p>
                    </div>
                    <p className="text-xs tabular-nums text-slate-500 dark:text-slate-400">
                        {overview ? overview.comparison : <>
                            {c.lowest} <span className="font-semibold text-slate-700 dark:text-slate-200">{series.formatValue(stats.low)}</span>
                            <span className="mx-1.5 text-slate-300 dark:text-slate-600">·</span>
                            {c.highest} <span className="font-semibold text-slate-700 dark:text-slate-200">{series.formatValue(stats.high)}</span>
                        </>}
                    </p>
                </div>}
                {loading ? <div role="status" className="flex h-72 items-center justify-center text-sm text-slate-500"><span className="mr-2 h-4 w-4 animate-spin rounded-full border-2 border-slate-200 border-t-blue-600" />{c.loading}</div>
                    : error ? <div role="alert" className="py-12 text-center"><p className="text-sm text-rose-600 dark:text-rose-400">{c.failed}</p><button type="button" onClick={() => { setLoading(true); setError(false); setAttempt(value => value + 1); }} className="mt-3 rounded-lg border border-slate-200 px-4 py-2 text-sm dark:border-slate-700">{c.retry}</button></div>
                    : <>
                        <div id="macro-history-content">
                            {!filtered.length ? <div className="flex h-64 items-center justify-center text-center text-sm text-slate-500 dark:text-slate-400">{c.empty}</div>
                                : overview ? overview.chart : view === 'chart' ? <MacroSeriesChart points={filtered} label={series.title} formatValue={series.formatValue} formatAxis={series.formatAxis} />
                                    : <div className="space-y-4"><div className="overflow-x-auto rounded-xl border border-slate-200 dark:border-slate-800"><DataTable variant="compact"><thead><tr><th className="text-left">{c.date}</th><th className="text-right">{c.value} ({series.unit})</th><th className="text-right">{c.change}</th></tr></thead><tbody className="divide-y divide-slate-100 dark:divide-slate-800">{rows.slice((currentPage - 1) * PAGE_SIZE, currentPage * PAGE_SIZE).map(point => <tr key={point.date}><td className="whitespace-nowrap text-slate-500 dark:text-slate-400">{macroDate(point.date, lang)}</td><td className="text-right font-medium">{series.formatValue(point.close)}</td><td className="text-right text-slate-500 dark:text-slate-400">{point.change === null ? '—' : `${point.change > 0 ? '+' : ''}${series.formatValue(point.change)}`}</td></tr>)}</tbody></DataTable></div><Pagination page={currentPage} totalPages={totalPages} onPageChange={setPage} /></div>}
                        </div>
                        {points.length > 0 && <p className="text-xs text-slate-400 dark:text-slate-500">{c.available}: {macroDate(points[0].date, lang)} – {macroDate(points.at(-1)!.date, lang)}</p>}
                    </>}
            </div>
        </DialogPanel>
    </Dialog>;
}
