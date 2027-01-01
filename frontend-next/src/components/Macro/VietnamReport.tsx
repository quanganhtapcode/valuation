'use client';

import dynamic from 'next/dynamic';
import { useEffect, useState, useSyncExternalStore } from 'react';
import { RiArrowDownSLine, RiArrowRightUpLine, RiEqualizerLine, RiTableLine } from '@remixicon/react';
import DeferredPanel from '@/components/ui/DeferredPanel';
import SegmentedControl from '@/components/ui/SegmentedControl';
import { API } from '@/lib/api';
import { apiFetch } from '@/lib/api/fetch';
import { useLanguage } from '@/contexts/LanguageContext';
import { colors, PeriodChart, periodLabel, shift, type Frequency } from './PeriodChart';

const History = dynamic(() => import('./MacroHistoryModal'), { ssr: false });
type Labels = [string, string];
type Item = {
    code: string;
    name: Labels;
    unit: Labels;
    frequency: Frequency;
    latest: string;
    ended: boolean;
    values: Record<string, number>;
};
type Report = { groups: { id: string; label: Labels }[]; items: Item[] };
const frequencies: Frequency[] = ['M', 'Q', 'Y', 'D'];
const panel = 'rounded-xl border border-slate-200 bg-white dark:border-slate-800 dark:bg-slate-900';
const select = 'block w-full min-w-0 rounded-lg border border-slate-200 bg-white h-9 px-2 text-xs sm:text-sm font-medium text-slate-900 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-100';
const smallScreen = () => window.matchMedia('(max-width: 639px)').matches;
function subscribe(resize: () => void) {
    const media = window.matchMedia('(max-width: 639px)');
    media.addEventListener('change', resize);
    return () => media.removeEventListener('change', resize);
}

export default function VietnamReport() {
    const { lang } = useLanguage();
    const t = (vi: string, en: string, cn: string) => lang === 'vi' ? vi : lang === 'cn' ? cn : en;
    const index = lang === 'vi' ? 0 : 1;
    const small = useSyncExternalStore(subscribe, smallScreen, () => false);
    const [group, setGroup] = useState('overview');
    const [request, setRequest] = useState<{ group: string; report?: Report }>();
    const [retry, setRetry] = useState(0);
    const [filtersOpen, setFiltersOpen] = useState(false);
    const [view, setView] = useState<'seasonal' | 'trend'>('seasonal');
    const [preferred, setPreferred] = useState<Frequency>('M');
    const [period, setPeriod] = useState('');
    const [base, setBase] = useState('');
    const [selected, setSelected] = useState<Item | null>(null);

    useEffect(() => {
        const controller = new AbortController();
        apiFetch(API.MACRO_REPORT(group), { signal: controller.signal }).then(response => {
            if (!response.ok) throw Error();
            return response.json();
        }).then(report => {
            if (!controller.signal.aborted) setRequest({ group, report });
        }).catch(() => {
            if (!controller.signal.aborted) setRequest({ group });
        });
        return () => controller.abort();
    }, [group, retry]);

    if (request?.group !== group) return <div className="mt-4 h-72 animate-pulse rounded-xl bg-slate-100 dark:bg-slate-800" role="status" />;
    if (!request.report?.items.length) return <div className={panel + ' mt-4 p-6 text-sm'}>
        {t('Chưa tải được dữ liệu.', 'Data unavailable.', '暂无数据。')}
        <button className="ml-3 text-cyan-600" onClick={() => { setRequest(undefined); setRetry(retry + 1); }}>
            {t('Thử lại', 'Retry', '重试')}
        </button>
        {group !== 'overview' && <button className="ml-3" onClick={() => setGroup('overview')}>{t('Tổng quan', 'Overview', '概览')}</button>}
    </div>;

    const { groups, items: all } = request.report;
    const available = frequencies.filter(f => all.some(item => item.frequency === f));
    const frequency = available.includes(preferred) ? preferred : available[0];
    const items = all.filter(row => row.frequency === frequency);
    const daily = frequency === 'D';
    const annual = frequency === 'Y';
    const quarterly = frequency === 'Q';
    const canOverlay = !daily && !annual;
    const seasonal = canOverlay && view === 'seasonal';
    const step = annual ? 12 : quarterly ? 3 : 1;
    const count = annual ? 12 : quarterly ? 16 : 24;
    const periods = [...new Set(items.flatMap(row => Object.keys(row.values)))].sort().reverse();
    const current = period || periods.slice(0, 6).find(d => items.filter(row => row.values[d] != null).length >= items.length / 2) || periods[0];
    const comparison = base || (daily ? periods.find(date => date < current) || '' : shift(current, -step));
    const prior = canOverlay ? shift(current, -12) : '';
    const dates = daily ? [current] : Array.from({ length: count }, (_, i) => shift(current, (i - count + 1) * step));
    const years = colors.map((_, i) => Number(current.slice(0, 4)) - i);
    const locale = t('vi-VN', 'en-US', 'zh-CN');
    const number = new Intl.NumberFormat(locale, { maximumFractionDigits: 3 });
    const compact = new Intl.NumberFormat(locale, { notation: 'compact', maximumFractionDigits: 2 });
    const fmt = (value?: number) => value == null ? '—' : number.format(value);
    const display = (d: string) => periodLabel(d, frequency);
    const labels = {
        M: t('Tháng', 'Month', '月'), Q: t('Quý', 'Quarter', '季度'),
        Y: t('Năm', 'Year', '年'), D: t('Ngày', 'Day', '日'),
    };
    const previous = { M: t('Tháng trước', 'Previous month', '上月'), Q: t('Quý trước', 'Previous quarter', '上季度'),
        Y: t('Năm trước', 'Previous year', '上年'), D: t('Kỳ trước', 'Previous date', '上期') };
    const name = (row: Item) => row.name[index];
    const compareLabel = t('So với', 'Compare with', '对比');
    const tableLabel = t('Bảng số liệu', 'Data table', '数据表');
    const title = t('Chỉ tiêu', 'Indicator', '指标');
    const groupName = groups.find(g => g.id === group)?.label[index];
    const latestLabel = t('Kỳ cuối', 'Latest', '最新');
    const endedLabel = t('Đã ngừng', 'Ended', '已停更');
    const difference = (row: Item, date: string) => {
        const a = row.values[current], b = row.values[date];
        if (a == null || b == null) return '—';
        const delta = Math.round((a - b) * 1000) / 1000;
        const suffix = row.unit[0].startsWith('%') ? t(' đpt', ' pp', ' 个百分点') : '';
        return <span className={delta > 0 ? 'text-emerald-600 dark:text-emerald-400' : delta < 0 ? 'text-rose-500' : ''}>
            {delta > 0 ? '+' : ''}{fmt(delta)}{suffix}
        </span>;
    };
    function resetPeriod() {
        setPeriod('');
        setBase('');
    }
    const options = !daily && periods.map(date => <option key={date} value={date}>{display(date)}</option>);
    const legend = seasonal ? <div className="flex items-center gap-2 text-[11px] text-slate-500 dark:text-slate-400">
        {years.map((year, i) => <span key={year}><span style={{ color: colors[i] }}>●</span> {year}</span>)}
    </div> : <span className="text-xs text-slate-500 dark:text-slate-400">{daily ? t('120 kỳ gần nhất', 'Last 120 observations', '最近120期') : display(dates[0]) + ' – ' + display(current)}</span>;
    const chart = (row: Item, enlarged = false) => <PeriodChart values={row.values} frequency={frequency}
        seasonal={seasonal} years={years} dates={dates} comparison={comparison} unit={row.unit[index] || title}
        small={small && !enlarged} enlarged={enlarged} format={number.format} compact={compact.format}
        missing={t('Chưa có số liệu trong kỳ', 'No data in this period', '此期间暂无数据')} />;

    return <div className="space-y-1 sm:space-y-3">
        <div id="macro-charts" className="grid scroll-mt-28 grid-cols-[minmax(0,1fr)_auto_auto] items-center gap-x-2 gap-y-1 text-xs text-slate-500 lg:grid-cols-[minmax(0,1fr)_auto_auto_auto] dark:text-slate-400">
            <select aria-label={t('Nhóm chỉ tiêu', 'Category', '类别')} className={select} value={group}
                onChange={e => { setGroup(e.target.value); resetPeriod(); }}>
                {groups.map(g => <option key={g.id} value={g.id}>{g.label[index]}</option>)}
            </select>
            <select aria-label={t('Tần suất', 'Frequency', '频率')} className={select} value={frequency}
                disabled={available.length === 1} onChange={e => { setPreferred(e.target.value as Frequency); resetPeriod(); }}>
                {available.map(id => <option key={id} value={id}>{labels[id]}</option>)}
            </select>
            <a className="inline-flex h-9 items-center gap-1 font-medium text-cyan-700 lg:order-last dark:text-cyan-300" href="#macro-table" aria-label={tableLabel}>
                <RiTableLine className="h-4 w-4" />{t('Bảng', 'Table', '表格')}
            </a>
            <div className="col-span-full flex flex-wrap items-center justify-between gap-x-2 lg:hidden">
                <button type="button" className="inline-flex min-h-9 items-center gap-1 text-cyan-700 dark:text-cyan-300"
                    aria-expanded={filtersOpen} aria-controls="macro-options" onClick={() => setFiltersOpen(!filtersOpen)}>
                    <RiEqualizerLine className="h-4 w-4" />
                    {display(current)} · {compareLabel.toLowerCase()} {display(comparison)}
                    <RiArrowDownSLine className={'h-4 w-4 ' + (filtersOpen ? 'rotate-180' : '')} />
                </button>
                {small && legend}
            </div>
            <div id="macro-options" className={(filtersOpen ? 'grid' : 'hidden') + ' col-span-full grid-cols-2 items-center gap-2 pb-1 lg:col-span-1 lg:flex lg:pb-0'}>
                <label className="min-w-0 lg:w-36"><span className="lg:sr-only">{t('Kỳ báo cáo', 'Report period', '报告期')}</span>
                    {daily ? <input className={select} type="date" min={periods.at(-1)} max={periods[0]} value={current} onChange={e => setPeriod(e.target.value)} />
                        : <select className={select} value={current} onChange={e => setPeriod(e.target.value)}>{options}</select>}
                </label>
                <label className="min-w-0 lg:flex lg:items-center lg:gap-2"><span className="whitespace-nowrap">{compareLabel}</span>
                    {daily ? <input className={select} type="date" min={periods.at(-1)} max={periods[0]} value={comparison} onChange={e => setBase(e.target.value)} />
                        : <select className={select} value={base} onChange={e => setBase(e.target.value)}>
                            <option value="">{previous[frequency]}</option>{options}
                        </select>}
                </label>
                {canOverlay && <SegmentedControl ariaLabel={t('Kiểu biểu đồ', 'Chart view', '图表类型')} value={view} onChange={setView}
                    className="col-span-full [&_button]:px-2 [&_button]:text-xs"
                    options={[
                        { id: 'seasonal', label: t('Cùng kỳ', 'Seasonality', '同期比较') },
                        { id: 'trend', label: t(quarterly ? '16 quý' : '24 tháng', quarterly ? '16 quarters' : '24 months', quarterly ? '16季度' : '24个月') },
                    ]} />}
            </div>
        </div>
        <section aria-label={groupName} className="grid grid-cols-2 gap-2 sm:gap-3 xl:grid-cols-3">
            {items.map(row => <article key={row.code} id={'chart-' + row.code}
                className={panel + ' relative min-w-0 scroll-mt-28 p-2.5 target:ring-2 target:ring-cyan-500 sm:p-4'}>
                <h3 className="min-h-9 text-xs font-semibold leading-[18px] sm:min-h-10 sm:text-sm">
                    <button type="button" className="flex w-full items-start justify-between gap-1 text-left hover:text-cyan-600 after:absolute after:inset-0 after:z-10 sm:after:hidden"
                        aria-haspopup="dialog" onClick={() => setSelected(row)}>
                        <span className="line-clamp-2 sm:line-clamp-none">{name(row)}</span><RiArrowRightUpLine aria-hidden="true" className="h-4 w-4 shrink-0 text-slate-400" />
                    </button>
                </h3>
                <div className="mt-1 flex flex-wrap items-baseline justify-between gap-x-2 text-[11px] tabular-nums text-slate-500 sm:text-xs dark:text-slate-400">
                    <span className="break-words"><strong className="mr-1 text-base text-slate-900 sm:text-xl dark:text-slate-100">{fmt(row.values[current])}</strong>{row.unit[index]}</span>
                    <span className="max-sm:w-full">{row.values[current] == null
                        ? (row.ended ? endedLabel : latestLabel) + ' ' + display(row.latest)
                        : <><span className="hidden sm:inline">{compareLabel} {display(comparison)} </span>{difference(row, comparison)}</>}</span>
                </div>
                {!small && <div className="my-2 flex justify-between text-xs text-slate-500"><span>{display(current)}</span>{legend}</div>}
                <DeferredPanel height={small ? 92 : 186}>{chart(row)}</DeferredPanel>
            </article>)}
        </section>
        <section id="macro-table" className={panel + ' scroll-mt-28 overflow-hidden'}>
            <div className="flex items-center justify-between gap-2 p-3 text-sm">
                <h3 className="font-semibold">{groupName} · {items.length} {t('chỉ tiêu', 'indicators', '项指标')}</h3>
                <a href="#macro-charts" className="shrink-0 text-cyan-700 dark:text-cyan-300">{t('Biểu đồ', 'Charts', '图表')} ↑</a>
            </div>
            <div className="overflow-x-auto">
                <table className="w-full whitespace-nowrap text-right text-xs tabular-nums sm:text-sm [&_td]:px-3">
                    <thead className="bg-slate-100 text-xs dark:bg-slate-800"><tr>
                        {[title, display(current), display(comparison), t('Chênh lệch', 'Difference', '差额'),
                            ...(prior ? [display(prior), t('Δ cùng kỳ', 'YoY Δ', '同比差额')] : []), latestLabel].map((label, i) =>
                            <th key={i} className={'p-3 font-medium ' + (i === 0 ? 'sticky left-0 bg-slate-100 text-left dark:bg-slate-800' : '')}>{label}</th>)}
                    </tr></thead>
                    <tbody>{items.map(row => <tr key={row.code} className="border-t border-slate-100 bg-white hover:bg-slate-50 dark:border-slate-800 dark:bg-slate-900 dark:hover:bg-slate-800">
                        <th className="sticky left-0 w-[40vw] min-w-32 max-w-[42vw] whitespace-normal bg-inherit p-3 text-left font-medium sm:w-80">
                            <a className="text-cyan-700 hover:underline dark:text-cyan-300" href={'#chart-' + row.code}>{name(row)}</a>
                            <span className="block text-[11px] text-slate-500 dark:text-slate-400">{row.unit[index]}</span>
                        </th>
                        <td className="font-semibold">{fmt(row.values[current])}</td>
                        <td>{fmt(row.values[comparison])}</td>
                        <td>{difference(row, comparison)}</td>
                        {prior && <><td>{fmt(row.values[prior])}</td><td>{difference(row, prior)}</td></>}
                        <td><button className="underline decoration-dotted" onClick={() => { setPeriod(row.latest); setBase(''); document.getElementById('chart-' + row.code)?.scrollIntoView(); }}>{display(row.latest)}</button>{row.ended && <span className="block text-[11px] text-slate-500 dark:text-slate-400">{endedLabel}</span>}</td>
                    </tr>)}</tbody>
                </table>
            </div>
            <p className="border-t border-slate-200 p-4 text-xs text-slate-500 dark:border-slate-800 dark:text-slate-400">{t('Chênh lệch tính theo đơn vị gốc, riêng tỷ lệ tính bằng điểm phần trăm (đpt). Dấu — là kỳ chưa có số liệu.', 'Differences use original units or percentage points for rates. A dash means unavailable.', '差额采用原单位，比率采用百分点。横线表示暂无数据。')}</p>
        </section>
        {selected && <History key={selected.code} onClose={() => setSelected(null)} series={{
            symbol: selected.code, title: name(selected), unit: selected.unit[index], formatValue: fmt, formatAxis: compact.format,
            observations: Object.entries(selected.values).map(([date, close]) => ({ date, close })),
        }} preview={<div className="space-y-3">
            <div className="flex flex-wrap items-baseline justify-between gap-2 text-xs">
                <span>{display(current)} <strong className="text-xl">{fmt(selected.values[current])}</strong> {selected.unit[index]}</span>
                <span>{compareLabel} {display(comparison)} {difference(selected, comparison)}</span>
            </div>
            {legend}{chart(selected, true)}
        </div>} />}
    </div>;
}
