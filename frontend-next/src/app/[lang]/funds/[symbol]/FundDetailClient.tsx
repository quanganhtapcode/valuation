'use client';

import { chartColors, chartAxisTick, chartCursor, chartTooltipClass } from '@/lib/chartTheme';
import Link from 'next/link';
import dynamic from 'next/dynamic';
import FundsTabs from '@/components/Funds/FundsTabs';
import { useMemo, useState } from 'react';
import { CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import { useLanguage } from '@/contexts/LanguageContext';
import { fundTypeLabel } from '@/lib/funds/copy';
import { fundDetailCopy } from '@/lib/funds/detailCopy';
import type { FundDetail } from '@/lib/api/funds';
import SegmentedControl from '@/components/ui/SegmentedControl';

const FundsComparison = dynamic(() => import('@/components/Funds/FundsComparison'), {
    loading: () => <div aria-busy="true" className="h-[520px] animate-pulse rounded-lg bg-slate-100 dark:bg-slate-800" />,
});

export default function FundDetailClient({ detail }: { detail: FundDetail }) {
    const { lang } = useLanguage();
    const t = fundDetailCopy[lang];
    const locale = { vi: 'vi-VN', en: 'en-US' }[lang];
    const [tab, setTab] = useState<'nav' | 'compare'>('nav');
    const [comparisonVisited, setComparisonVisited] = useState(false);
    const [range, setRange] = useState('3');
    const fund = detail.fund;
    const numberFormatter = useMemo(() => new Intl.NumberFormat(locale, { maximumFractionDigits: 2 }), [locale]);
    const format = (value: number) => numberFormatter.format(value);
    const points = useMemo(() => {
        if (range === 'all' || !detail.history.length) return detail.history;
        const end = new Date(`${detail.history[detail.history.length - 1].date}T00:00:00Z`);
        end.setUTCFullYear(end.getUTCFullYear() - Number(range));
        const start = end.toISOString().slice(0, 10);
        return detail.history.filter(point => point.date >= start);
    }, [detail.history, range]);
    const chartPoints = useMemo(() => points.map(point => ({ ...point, time: Date.parse(`${point.date}T00:00:00Z`) })), [points]);
    const periods = [
        { id: '1', label: '1Y', ariaLabel: t.one },
        { id: '3', label: '3Y', ariaLabel: t.three },
        { id: '5', label: '5Y', ariaLabel: t.five },
        { id: 'all', label: t.all },
    ];
    return <div className="min-h-screen bg-slate-50 text-slate-900 dark:bg-slate-950 dark:text-slate-100">
        <div className="mx-auto max-w-[1600px] space-y-6 p-4 md:p-6">
            <header className="mb-3 sm:mb-5">
                <Link href={`/${lang}/funds`} className="text-sm text-slate-500 hover:text-blue-600">← {t.back}</Link>
                <h1 className="mt-2 text-2xl font-bold leading-tight tracking-tight sm:mt-4 sm:text-3xl md:text-4xl">{fund.short_name} <span className="text-blue-600 dark:text-blue-400">{t.history}</span></h1>
                <div className="mt-2 hidden h-1 w-32 rounded bg-blue-500 sm:block" />
                <p className="mt-2 text-sm sm:mt-3 text-slate-600 dark:text-slate-300 md:text-base">{fund.name}</p>
                <div className="mt-3 sm:mt-5" />
                <FundsTabs value={tab} onChange={value => { setTab(value); if (value === 'compare') setComparisonVisited(true); }} />
            </header>
            <div id="fund-panel-compare" role="tabpanel" aria-labelledby="fund-tab-compare" hidden={tab !== 'compare'}>{comparisonVisited && <FundsComparison initialDetail={detail} />}</div>
            <div id="fund-panel-nav" role="tabpanel" aria-labelledby="fund-tab-nav" hidden={tab !== 'nav'} className="space-y-6">
            <dl className="grid gap-x-8 gap-y-4 border-y border-slate-200 py-5 sm:grid-cols-2 lg:grid-cols-3 dark:border-slate-800">
                {[{ label: t.nav, value: `${format(fund.nav)} ${t.unit} · ${fund.nav_update_at}` },
                    { label: t.fee, value: fund.management_fee == null ? t.unavailable : `${format(fund.management_fee)}${t.perYear}` },
                    { label: t.inception, value: fund.inception_date || t.unavailable },
                    { label: t.owner, value: fund.fund_owner_name }, { label: t.type, value: fundTypeLabel(fund.fund_type, lang) }].map(item =>
                    <div key={item.label}><dt className="text-xs text-slate-500">{item.label}</dt><dd className="mt-1 text-sm font-semibold">{item.value}</dd></div>)}
            </dl>
            <section aria-labelledby="nav-history-title">
                <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
                    <h2 id="nav-history-title" className="text-base font-bold sm:text-lg">{t.history}</h2>
                    <SegmentedControl ariaLabel={t.history} value={range} onChange={setRange} options={periods}
                        className="[&_button]:px-2 [&_button]:py-1 [&_button]:text-xs" />
                </div>
                {detail.history_stale && <p role="status" className="mb-3 text-sm text-amber-600">{detail.history_available ? t.stale : t.noHistory}</p>}
                {points.length > 1 ? <div className="h-[340px] rounded-xl bg-white ring-1 ring-slate-200 [--chart-grid:#e2e8f0] [--chart-muted:#475569] sm:h-[420px] dark:ring-slate-700">
                    <ResponsiveContainer width="100%" height="100%"><LineChart data={chartPoints} margin={{ top: 20, right: 16, left: 6, bottom: 12 }}>
                        <CartesianGrid strokeDasharray="3 4" stroke="var(--chart-grid)" vertical={false} />
                        <XAxis dataKey="time" type="number" scale="time" domain={['dataMin', 'dataMax']} minTickGap={60} tick={chartAxisTick} axisLine={false} tickLine={false} tickFormatter={value => new Date(Number(value)).toISOString().slice(0, 7)} />
                        <YAxis width="auto" tickMargin={6} domain={['auto', 'auto']} tick={chartAxisTick} axisLine={false} tickLine={false} tickFormatter={value => format(Number(value))} />
                        <Tooltip cursor={chartCursor} content={({ active, payload, label }) => active && payload?.length ? <div className={chartTooltipClass}><p className="text-slate-500">{new Date(Number(label)).toISOString().slice(0, 10)}</p><p className="mt-1 font-semibold text-blue-600">NAV: {format(Number(payload[0].value))} {t.unit}</p></div> : null} />
                        <Line type="monotone" dataKey="nav" stroke={chartColors.primary} strokeWidth={2} dot={false} isAnimationActive={false} />
                    </LineChart></ResponsiveContainer>
                </div> : <p className="py-12 text-center text-sm text-slate-500">{t.noHistory}</p>}
                {points.length > 0 && <p className="mt-2 text-xs text-slate-500">{points[0].date} — {points[points.length - 1].date} · {t.source}</p>}
            </section>
            </div>
        </div>
    </div>;
}
