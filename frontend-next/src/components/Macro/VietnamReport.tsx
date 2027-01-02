'use client';

import dynamic from 'next/dynamic';
import { useEffect, useState, useSyncExternalStore } from 'react';
import { RiArrowRightUpLine, RiTableLine } from '@remixicon/react';
import DeferredPanel from '@/components/ui/DeferredPanel';
import { API } from '@/lib/api';
import { apiFetch } from '@/lib/api/fetch';
import { useLanguage } from '@/contexts/LanguageContext';
import { groupFolders } from './macroGroups';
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
    const sections = frequencies.map(frequency => ({ frequency, items: all.filter(row => row.frequency === frequency) }))
        .filter(section => section.items.length);
    const items = sections.flatMap(section => section.items);
    const seasonal = (row: Item) => row.frequency === 'M' || row.frequency === 'Q';
    const step = { Y: 12, Q: 3, M: 1, D: 0 };
    // Every indicator shows its own latest period, whatever the others have reached.
    const before = (row: Item) => row.frequency === 'D' ? Object.keys(row.values).filter(date => date < row.latest).sort().at(-1) ?? '' : shift(row.latest, -step[row.frequency]);
    const yearAgo = (row: Item) => shift(row.latest, -12);
    const yearsOf = (latest: string) => colors.map((_, i) => Number(latest.slice(0, 4)) - i);
    const newestOf = (rows: Item[]) => rows.map(row => row.latest).sort().at(-1) ?? '';
    const locale = t('vi-VN', 'en-US', 'zh-CN');
    const number = new Intl.NumberFormat(locale, { maximumFractionDigits: 3 });
    const compact = new Intl.NumberFormat(locale, { notation: 'compact', maximumFractionDigits: 2 });
    const fmt = (value?: number) => value == null ? '—' : number.format(value);
    const display = (row: Item, date = row.latest) => periodLabel(date, row.frequency);
    const headings = {
        M: t('Theo tháng', 'Monthly', '月度'), Q: t('Theo quý', 'Quarterly', '季度'),
        Y: t('Theo năm', 'Yearly', '年度'), D: t('Theo ngày', 'Daily', '每日'),
    };
    const name = (row: Item) => row.name[index];
    const compareLabel = t('So với', 'vs', '对比');
    const tableLabel = t('Bảng số liệu', 'Data table', '数据表');
    const title = t('Chỉ tiêu', 'Indicator', '指标');
    const overviewLabel = t('Tổng quan', 'Overview', '概览');
    const folders = groupFolders(groups, lang);
    const groupName = folders.flatMap(folder => folder.groups).find(g => g.id === group)?.label ?? overviewLabel;
    const endedLabel = t('Đã ngừng', 'Ended', '已停更');
    const difference = (row: Item, date: string) => {
        const a = row.values[row.latest], b = row.values[date];
        if (a == null || b == null) return '—';
        const delta = Math.round((a - b) * 1000) / 1000;
        const suffix = row.unit[0].startsWith('%') ? t(' đpt', ' pp', ' 个百分点') : '';
        return <span className={delta > 0 ? 'text-emerald-600 dark:text-emerald-400' : delta < 0 ? 'text-rose-500' : ''}>
            {delta > 0 ? '+' : ''}{fmt(delta)}{suffix}
        </span>;
    };
    const yearLegend = (latest: string) => <span className="flex items-center gap-2 text-[11px] text-slate-500 dark:text-slate-400">
        {yearsOf(latest).map((year, i) => <span key={year}><span style={{ color: colors[i] }}>●</span> {year}</span>)}
    </span>;
    const legend = (row: Item) => seasonal(row) ? yearLegend(row.latest)
        : <span>{row.frequency === 'D' ? t('120 kỳ gần nhất', 'Last 120 observations', '最近120期') : display(row, shift(row.latest, -11 * step.Y)) + ' – ' + display(row)}</span>;
    const chart = (row: Item, enlarged = false) => <PeriodChart values={row.values} frequency={row.frequency}
        seasonal={seasonal(row)} years={yearsOf(row.latest)} comparison={before(row)} unit={row.unit[index] || title}
        dates={row.frequency === 'D' ? [row.latest] : Array.from({ length: 12 }, (_, i) => shift(row.latest, (i - 11) * step[row.frequency]))}
        small={small && !enlarged} enlarged={enlarged} format={number.format} compact={compact.format}
        missing={t('Chưa có số liệu', 'No data', '暂无数据')} />;

    return <div className="space-y-1 sm:space-y-3">
        <div id="macro-charts" className="grid scroll-mt-28 grid-cols-[minmax(0,1fr)_auto] items-center gap-x-2 gap-y-1 text-xs text-slate-500 dark:text-slate-400">
            <select aria-label={t('Nhóm chỉ tiêu', 'Category', '类别')} className={select} value={group}
                onChange={e => setGroup(e.target.value)}>
                <option value="overview">{overviewLabel}</option>
                {folders.map(folder => <optgroup key={folder.name} label={folder.name}>
                    {folder.groups.map(g => <option key={g.id} value={g.id}>{g.label}</option>)}
                </optgroup>)}
            </select>
            <a className="inline-flex h-9 items-center gap-1 font-medium text-cyan-700 dark:text-cyan-300" href="#macro-table" aria-label={tableLabel}>
                <RiTableLine className="h-4 w-4" />{t('Bảng', 'Table', '表格')}
            </a>
        </div>
        {sections.map(section => <section key={section.frequency} aria-label={groupName + ' · ' + headings[section.frequency]} className="space-y-2 pt-1">
            <div className="flex min-h-5 items-center justify-between gap-2">
                <h3 className="text-sm font-semibold text-slate-700 dark:text-slate-300">{headings[section.frequency]}</h3>
                {small && seasonal(section.items[0]) && yearLegend(newestOf(section.items))}
            </div>
            <div className="grid grid-cols-2 gap-2 sm:gap-3 xl:grid-cols-3">
                {section.items.map(row => <article key={row.code} id={'chart-' + row.code}
                    className={panel + ' relative min-w-0 scroll-mt-28 p-2.5 target:ring-2 target:ring-cyan-500 sm:p-4'}>
                    <h4 className="min-h-9 text-xs font-semibold leading-[18px] sm:min-h-10 sm:text-sm">
                        <button type="button" className="flex w-full items-start justify-between gap-1 text-left hover:text-cyan-600 after:absolute after:inset-0 after:z-10 sm:after:hidden"
                            aria-haspopup="dialog" onClick={() => setSelected(row)}>
                            <span className="line-clamp-2 sm:line-clamp-none">{name(row)}</span><RiArrowRightUpLine aria-hidden="true" className="h-4 w-4 shrink-0 text-slate-400" />
                        </button>
                    </h4>
                    <div className="mt-1 flex flex-wrap items-baseline justify-between gap-x-2 text-[11px] tabular-nums text-slate-500 sm:text-xs dark:text-slate-400">
                        <span className="break-words"><strong className="mr-1 text-base text-slate-900 sm:text-xl dark:text-slate-100">{fmt(row.values[row.latest])}</strong>{row.unit[index]}</span>
                        <span className="max-sm:w-full">{small ? display(row) : compareLabel + ' ' + display(row, before(row))} {difference(row, before(row))}</span>
                    </div>
                    {(!small || row.ended || (seasonal(row) && row.latest.slice(0, 4) !== newestOf(section.items).slice(0, 4))) && <div className="my-1 flex flex-wrap justify-between gap-x-2 text-xs text-slate-500 sm:my-2 dark:text-slate-400">
                        <span>{!small && display(row)}{row.ended && (small ? '' : ' · ') + endedLabel}</span>{(!small || seasonal(row)) && legend(row)}
                    </div>}
                    <DeferredPanel height={small ? 92 : 186}>{chart(row)}</DeferredPanel>
                </article>)}
            </div>
        </section>)}
        <section id="macro-table" className={panel + ' scroll-mt-28 overflow-hidden'}>
            <div className="flex items-center justify-between gap-2 p-3 text-sm">
                <h3 className="font-semibold">{groupName} · {items.length} {t('chỉ tiêu', 'indicators', '项指标')}</h3>
                <a href="#macro-charts" className="shrink-0 text-cyan-700 dark:text-cyan-300">{t('Biểu đồ', 'Charts', '图表')} ↑</a>
            </div>
            <div className="overflow-x-auto">
                <table className="w-full whitespace-nowrap text-right text-xs tabular-nums sm:text-sm [&_td]:px-3">
                    <thead className="bg-slate-100 text-xs dark:bg-slate-800"><tr>
                        {[title, t('Kỳ', 'Period', '时期'), t('Mới nhất', 'Latest', '最新'), t('Kỳ trước', 'Previous', '上期'), t('Chênh lệch', 'Difference', '差额'),
                            t('Cùng kỳ năm trước', 'Year earlier', '去年同期'), t('Δ cùng kỳ', 'YoY Δ', '同比差额')].map((label, i) =>
                            <th key={i} className={'p-3 font-medium ' + (i === 0 ? 'sticky left-0 bg-slate-100 text-left dark:bg-slate-800' : '')}>{label}</th>)}
                    </tr></thead>
                    <tbody>{items.map(row => <tr key={row.code} className="border-t border-slate-100 bg-white hover:bg-slate-50 dark:border-slate-800 dark:bg-slate-900 dark:hover:bg-slate-800">
                        <th className="sticky left-0 w-[40vw] min-w-32 max-w-[42vw] whitespace-normal bg-inherit p-3 text-left font-medium sm:w-80">
                            <a className="text-cyan-700 hover:underline dark:text-cyan-300" href={'#chart-' + row.code}>{name(row)}</a>
                            <span className="block text-[11px] text-slate-500 dark:text-slate-400">{row.unit[index]}</span>
                        </th>
                        <td>{display(row)}{row.ended && <span className="block text-[11px] text-slate-500 dark:text-slate-400">{endedLabel}</span>}</td>
                        <td className="font-semibold">{fmt(row.values[row.latest])}</td>
                        <td>{fmt(row.values[before(row)])}</td>
                        <td>{difference(row, before(row))}</td>
                        <td>{seasonal(row) ? fmt(row.values[yearAgo(row)]) : '—'}</td>
                        <td>{seasonal(row) ? difference(row, yearAgo(row)) : '—'}</td>
                    </tr>)}</tbody>
                </table>
            </div>
            <p className="border-t border-slate-200 p-4 text-xs text-slate-500 dark:border-slate-800 dark:text-slate-400">{t('Chênh lệch tính theo đơn vị gốc, riêng tỷ lệ tính bằng điểm phần trăm (đpt). Dấu — là kỳ chưa có số liệu.', 'Differences use original units or percentage points for rates. A dash means unavailable.', '差额采用原单位，比率采用百分点。横线表示暂无数据。')}</p>
        </section>
        {selected && <History key={selected.code} onClose={() => setSelected(null)} series={{
            symbol: selected.code, title: name(selected), unit: selected.unit[index], formatValue: fmt, formatAxis: compact.format,
            observations: Object.entries(selected.values).map(([date, close]) => ({ date, close })),
        }} preview={{
            value: fmt(selected.values[selected.latest]),
            period: t('Mới nhất', 'Latest', '最新') + ' · ' + display(selected),
            comparison: <>{compareLabel} {display(selected, before(selected))} {difference(selected, before(selected))}</>,
            chart: <div className="space-y-3 text-xs text-slate-500 dark:text-slate-400">{legend(selected)}{chart(selected, true)}</div>,
        }} />}
    </div>;
}
