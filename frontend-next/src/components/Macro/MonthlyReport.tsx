'use client';

import { useEffect, useState } from 'react';
import { Bar, BarChart, CartesianGrid, Cell, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import { API } from '@/lib/api';
import { apiFetch } from '@/lib/api/fetch';
import { chartAxisTick, chartCursor, chartTooltipStyle } from '@/lib/chartTheme';
import { useLanguage } from '@/contexts/LanguageContext';

type Labels = [string, string];
type Item = {
    code: string;
    name: Labels;
    unit: Labels;
    latest: string;
    values: Record<string, number | undefined>;
};
type Report = { groups: { id: string; label: Labels }[]; items: Item[] };

function shift(month: string, offset: number) {
    const [y, m] = month.split('-').map(Number);
    return new Date(Date.UTC(y, m - 1 + offset, 1)).toISOString().slice(0, 7);
}

const display = (month: string) => month.split('-').reverse().join('/');
const colors = ['#0891b2', '#e39322', '#8797b0'];
const panel = 'rounded-xl border border-slate-200 bg-white dark:border-slate-800 dark:bg-slate-900';
const select = 'block mt-1 w-full rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm font-medium text-slate-900 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-100';

export default function MonthlyReport() {
    const { lang } = useLanguage();
    const t = (vi: string, en: string, cn: string) => lang === 'vi' ? vi : lang === 'cn' ? cn : en;
    const index = lang === 'vi' ? 0 : 1;
    const name = (row: Item) => row.name[index].replace(' (S&P Global)', '');
    const [group, setGroup] = useState('overview');
    const [request, setRequest] = useState<{ group: string; report?: Report }>();
    const [retry, setRetry] = useState(0);
    const [code, setCode] = useState('');
    const [period, setPeriod] = useState('');
    const [base, setBase] = useState('');

    useEffect(() => {
        let active = true;
        apiFetch(API.MACRO_MONTHLY(group)).then(response => {
            if (!response.ok) throw Error();
            return response.json();
        }).then(report => {
            if (active) setRequest({ group, report });
        }).catch(() => {
            if (active) setRequest({ group });
        });
        return () => { active = false; };
    }, [group, retry]);

    if (request?.group !== group) return <div className="mt-4 h-72 animate-pulse rounded-xl bg-slate-100 dark:bg-slate-800" role="status" />;
    if (!request.report?.items.length) return <div className={panel + ' mt-4 p-6 text-sm'}>
        {t('Chưa tải được dữ liệu tháng.', 'Monthly data unavailable.', '暂无月度数据。')}
        <button className="ml-3 text-cyan-600" onClick={() => { setRequest(undefined); setRetry(retry + 1); }}>
            {t('Thử lại', 'Retry', '重试')}
        </button>
        {group !== 'overview' && <button className="ml-3" onClick={() => setGroup('overview')}>{t('Tổng quan', 'Overview', '概览')}</button>}
    </div>;

    const { items, groups } = request.report;
    const item = items.find(row => row.code === code) ?? items[0];
    const months = [...new Set(items.flatMap(row => Object.keys(row.values)))].sort().reverse();
    // Prefer a recent, broadly reported month over a single early release.
    const current = period || months.slice(0, 6).find(m => items.filter(row => row.values[m] != null).length >= items.length / 2) || months[0];
    const comparison = base || shift(current, -1);
    const prior = shift(current, -12);
    const locale = t('vi-VN', 'en-US', 'zh-CN');
    const number = new Intl.NumberFormat(locale, { maximumFractionDigits: 3 });
    const compact = new Intl.NumberFormat(locale, { notation: 'compact', maximumFractionDigits: 1 });
    const fmt = (value?: number) => value == null ? '—' : number.format(value);
    const difference = (row: Item, month: string) => {
        const a = row.values[current], b = row.values[month];
        if (a == null || b == null) return '—';
        const delta = Math.round((a - b) * 1000) / 1000;
        const suffix = row.unit[0].startsWith('%') ? t(' đpt', ' pp', ' 个百分点') : '';
        return <span className={delta > 0 ? 'text-emerald-600 dark:text-emerald-400' : delta < 0 ? 'text-rose-500' : ''}>
            {delta > 0 ? '+' : ''}{fmt(delta)}{suffix}
        </span>;
    };
    const trend = Array.from({ length: 24 }, (_, i) => {
        const date = shift(current, i - 23);
        return { date: display(date), value: item.values[date], selected: date === current || date === comparison };
    });
    const years = colors.map((_, i) => Number(current.slice(0, 4)) - i);
    const seasonal: Array<{ month: string } & Record<number, number | undefined>> = Array.from({ length: 12 }, (_, i) => {
        const month = String(i + 1).padStart(2, '0');
        return { month, ...Object.fromEntries(years.map(year => [year, item.values[year + '-' + month]])) };
    });
    const axes = <>
        <CartesianGrid vertical={false} stroke="var(--chart-grid)" strokeDasharray="3 4" />
        <YAxis width={55} tick={chartAxisTick} tickFormatter={compact.format} axisLine={false} tickLine={false} />
        <Tooltip cursor={chartCursor} contentStyle={chartTooltipStyle} formatter={value => fmt(Number(value))} />
    </>;
    const monthOptions = months.map(m => <option key={m} value={m}>{display(m)}</option>);
    const compareLabel = t('So với', 'Compare with', '对比月份');
    const title = t('Chỉ tiêu', 'Indicator', '指标');
    const missing = t('Không có số liệu trong giai đoạn này', 'No observations in this period', '此期间暂无数据');
    return <div className="mt-4 space-y-4">
        <div className="grid grid-cols-2 gap-3 text-xs text-slate-500 dark:text-slate-400 md:grid-cols-[minmax(0,1fr)_160px_180px]">
            <label className="col-span-2 min-w-0 md:col-span-1">{t('Nhóm chỉ tiêu', 'Category', '类别')}
                <select className={select} value={group} onChange={e => {
                    setGroup(e.target.value); setCode(''); setPeriod(''); setBase('');
                }}>
                    {groups.map(g => <option key={g.id} value={g.id}>{g.label[index]}</option>)}
                </select>
            </label>
            <label>{t('Tháng báo cáo', 'Report month', '报告月份')}
                <select className={select} value={current} onChange={e => setPeriod(e.target.value)}>{monthOptions}</select>
            </label>
            <label>{compareLabel}
                <select className={select} value={base} onChange={e => setBase(e.target.value)}>
                    <option value="">{t('Tháng trước', 'Previous month', '上月')}</option>{monthOptions}
                </select>
            </label>
        </div>
        <section className={panel + ' overflow-hidden'}>
            <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-200 px-4 py-3 dark:border-slate-800">
                <div className="min-w-0 max-w-full">
                    <select aria-label={title} className="max-w-full truncate bg-transparent pr-2 font-semibold dark:bg-slate-900" value={item.code} onChange={e => setCode(e.target.value)}>
                        {items.map(row => <option key={row.code} value={row.code}>{name(row)}</option>)}
                    </select>
                    <p className="mt-1 text-xs text-slate-500 dark:text-slate-400">{t('Kỳ cuối', 'Latest', '最新')} {display(item.latest)}</p>
                </div>
                <div className="text-sm tabular-nums">
                    <span className="mr-2 text-xs text-slate-500">{display(current)}</span>
                    <strong className="text-xl">{fmt(item.values[current])}</strong> {item.unit[index]}
                    <div className="text-xs">{compareLabel} {display(comparison)} {difference(item, comparison)}</div>
                </div>
            </div>
            <div className="grid divide-y divide-slate-200 dark:divide-slate-800 lg:grid-cols-2 lg:divide-x lg:divide-y-0">
                <div className="min-w-0 p-4">
                    <h3 className="mb-4 text-sm font-semibold">{t('Diễn biến 24 tháng', '24-month trend', '24个月走势')}</h3>
                    <div className="h-56 text-center text-xs">
                        {trend.some(p => p.value != null) ? <ResponsiveContainer width="100%" height="100%" initialDimension={{ width: 300, height: 224 }}>
                            <BarChart data={trend} margin={{ right: 12 }}>
                                {axes}
                                <XAxis dataKey="date" tick={chartAxisTick} tickLine={false} axisLine={false} minTickGap={22} tickFormatter={date => date.slice(0, 3) + date.slice(-2)} />
                                <Bar dataKey="value" name={item.unit[index] || title} isAnimationActive={false} radius={[3, 3, 0, 0]}>
                                    {trend.map(p => <Cell key={p.date} fill={p.selected ? colors[0] : '#8ccbd7'} />)}
                                </Bar>
                            </BarChart>
                        </ResponsiveContainer> : missing}
                    </div>
                </div>
                <div className="min-w-0 p-4">
                    <div className="mb-4 flex flex-wrap justify-between gap-2 text-xs">
                        <h3 className="text-sm font-semibold">{t('So sánh cùng kỳ', 'Seasonality', '同期比较')}</h3>
                        <div className="flex items-center gap-3">{years.map((year, i) => <span key={year}><span style={{ color: colors[i] }}>●</span> {year}</span>)}</div>
                    </div>
                    <div className="h-56 text-center text-xs">
                        {seasonal.some(p => years.some(y => p[y] != null)) ? <ResponsiveContainer width="100%" height="100%" initialDimension={{ width: 300, height: 224 }}>
                            <LineChart data={seasonal} margin={{ right: 12 }}>
                                {axes}
                                <XAxis dataKey="month" interval={0} tick={chartAxisTick} tickLine={false} axisLine={false} />
                                {years.map((year, i) => <Line key={year} dataKey={String(year)} stroke={colors[i]} strokeWidth={i ? 2 : 3} dot={{ r: 2 }} isAnimationActive={false} />)}
                            </LineChart>
                        </ResponsiveContainer> : missing}
                    </div>
                </div>
            </div>
        </section>
        <section className={panel + ' overflow-hidden'}>
            <h3 className="px-4 py-3 text-sm font-semibold">{groups.find(g => g.id === group)?.label[index]} · {items.length} {t('chỉ tiêu', 'indicators', '项指标')}</h3>
            <div className="overflow-x-auto">
                <table className="w-full whitespace-nowrap text-right text-sm tabular-nums">
                    <thead className="bg-slate-100 text-xs dark:bg-slate-800"><tr>
                        {[title, t('Đơn vị', 'Unit', '单位'), display(current), display(comparison), t('Chênh lệch', 'Difference', '差额'), display(prior), t('Δ cùng kỳ', 'YoY Δ', '同比差额'), t('Kỳ cuối', 'Latest', '最新')].map((label, i) =>
                            <th key={i} className={'px-4 py-3 font-medium ' + (i === 0 ? 'sticky left-0 text-left bg-slate-100 dark:bg-slate-800' : '')}>{label}</th>)}
                    </tr></thead>
                    <tbody>{items.map(row => <tr key={row.code} className={'border-t border-slate-100 dark:border-slate-800 ' + (row === item ? 'bg-cyan-50 dark:bg-cyan-950' : 'bg-white hover:bg-slate-50 dark:bg-slate-900 dark:hover:bg-slate-800')}>
                        <th className="sticky left-0 max-w-[42vw] whitespace-normal bg-inherit text-left font-medium sm:max-w-xs">
                            <button className="w-full px-4 py-3 text-left text-cyan-700 dark:text-cyan-300" aria-pressed={row === item} onClick={() => setCode(row.code)}>{name(row)}</button>
                        </th>
                        <td className="px-4 text-xs text-slate-500 dark:text-slate-400">{row.unit[index]}</td>
                        <td className="px-4 font-semibold">{fmt(row.values[current])}</td>
                        <td className="px-4">{fmt(row.values[comparison])}</td>
                        <td className="px-4">{difference(row, comparison)}</td>
                        <td className="px-4">{fmt(row.values[prior])}</td>
                        <td className="px-4">{difference(row, prior)}</td>
                        <td className="px-4"><button className="underline decoration-dotted" onClick={() => { setCode(row.code); setPeriod(row.latest); setBase(''); }}>{display(row.latest)}</button></td>
                    </tr>)}</tbody>
                </table>
            </div>
            <p className="border-t border-slate-200 p-4 text-xs text-slate-500 dark:border-slate-800 dark:text-slate-400">{t('Chọn tên chỉ tiêu để xem biểu đồ. Chênh lệch tính theo đơn vị gốc, riêng tỷ lệ tính bằng điểm phần trăm (đpt). Dấu — là kỳ chưa có số liệu.', 'Select an indicator to chart it. Differences use original units or percentage points for rates. A dash means unavailable.', '选择指标查看图表。差额采用原单位，比率采用百分点。横线表示暂无数据。')}</p>
        </section>
    </div>;
}
