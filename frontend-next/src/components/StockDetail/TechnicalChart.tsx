'use client';

import { memo, useMemo, useState } from 'react';
import { Bar, CartesianGrid, Cell, ComposedChart, Line, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import { priceBars, studySeries, type PriceBar, type Study } from '@/lib/market/indicators';
import { chartAxisTick, chartColors, chartCursor, chartTooltipClass } from '@/lib/chartTheme';
import { useLanguage } from '@/contexts/LanguageContext';
import { localizedCopy } from '@/lib/i18n/copy';
import { translations } from '@/lib/i18n/translations';
import SegmentedControl from '@/components/ui/SegmentedControl';
import { macroDate } from '../Macro/macroData';

const studies: Study[] = ['RSI', 'MA', 'MACD', 'ATR', 'Stoch', 'ROC'];
const labels = { RSI: 'RSI (14)', MA: 'SMA 20', MACD: 'MACD (12, 26)', ATR: 'ATR (14)', Stoch: 'Stoch %K (14)', ROC: 'ROC (12)' };
const options = studies.map(id => ({ id, label: id, hint: labels[id] }));
const activeDot = { r: 4, stroke: 'var(--chart-surface)', strokeWidth: 2 };
const guides: Record<Study, number[]> = { RSI: [30, 70], MA: [], MACD: [0], ATR: [], Stoch: [20, 80], ROC: [0] };

function TechnicalChart({ history, weekly }: { history: readonly PriceBar[]; weekly: boolean }) {
    const { lang } = useLanguage();
    const copy = localizedCopy[lang].components_StockDetail_TechnicalChart;
    const [study, setStudy] = useState<Study>('RSI');
    const bars = useMemo(() => priceBars(history, weekly), [history, weekly]);
    const rows = useMemo(() => studySeries(bars, study).slice(-90).map(({ time: date, value, signal }) => ({
        date, time: Date.parse(date), value, signal,
        histogram: study === 'MACD' && signal !== undefined ? value - signal : undefined,
    })), [bars, study]);
    const ticks = useMemo(() => {
        const count = Math.min(rows.length, 5);
        return [...new Set(Array.from({ length: count }, (_, i) => rows[Math.round(i * (rows.length - 1) / Math.max(1, count - 1))].time))];
    }, [rows]);
    // Same date labels as the other charts: DD/MM, or MM/YY for longer spans.
    const long = rows.length > 1 && rows[rows.length - 1].time - rows[0].time >= 180 * 86400000;
    const dateTick = (time: number) => {
        const date = new Date(time).toISOString();
        return long ? `${date.slice(5, 7)}/${date.slice(2, 4)}` : `${date.slice(8, 10)}/${date.slice(5, 7)}`;
    };
    const last = rows.at(-1);
    const bounded = study === 'RSI' || study === 'Stoch';
    const secondary = study === 'MA' ? 'SMA 50' : copy.signal;
    const formatter = new Intl.NumberFormat(translations[lang].overview.locale, { maximumFractionDigits: 2 });
    const format = (value: number) => formatter.format(value) + (study === 'ROC' ? '%' : '');
    const source = weekly ? copy.weeklyThrough : copy.dailyThrough;

    return (
        <section className="min-w-0 rounded-xl border border-slate-200 bg-white p-3 dark:border-slate-800 dark:bg-slate-900 sm:p-4">
            <div className="flex flex-wrap items-center justify-between gap-3">
                <SegmentedControl ariaLabel={copy.indicator} value={study} onChange={setStudy} options={options}
                    className="[&_button]:px-2 [&_button]:py-1 [&_button]:text-xs sm:[&_button]:px-3" />
                <span className="hidden text-xs text-slate-500 dark:text-slate-400 sm:inline">{source} {bars.at(-1)?.time}</span>
            </div>
            {last ? <>
                <div aria-live="polite" className="my-3 flex flex-wrap gap-x-4 gap-y-1 text-xs text-slate-500 dark:text-slate-400">
                    {[{ name: labels[study], value: last.value, color: chartColors.primary },
                        { name: secondary, value: last.signal, color: chartColors.warning }].map(item => item.value !== undefined &&
                        <span key={item.name} className="flex items-center gap-1.5">
                            <span className="h-2 w-2 rounded-full" style={{ backgroundColor: item.color }} />{item.name}
                            <strong className="text-sm font-semibold tabular-nums text-slate-900 dark:text-slate-100">{format(item.value)}</strong>
                        </span>)}
                </div>
                <div className="h-52 min-w-0 sm:h-72">
                    <ResponsiveContainer width="100%" height="100%" minWidth={0} debounce={80}>
                        <ComposedChart data={rows} margin={{ top: 8, right: 12, bottom: 0, left: 0 }}>
                            <CartesianGrid vertical={false} stroke="var(--chart-grid)" strokeDasharray="3 4" />
                            <XAxis dataKey="time" type="number" scale="time" domain={['dataMin', 'dataMax']} ticks={ticks} tickFormatter={dateTick}
                                axisLine={false} tickLine={false} minTickGap={24} tick={chartAxisTick} tickMargin={10} height={32} />
                            <YAxis width="auto" domain={bounded ? [0, 100] : ['auto', 'auto']} ticks={bounded ? [0, guides[study][0], 50, guides[study][1], 100] : undefined}
                                tickCount={5} tickFormatter={format} axisLine={false} tickLine={false} tick={chartAxisTick} tickMargin={6} />
                            {guides[study].map(y => <ReferenceLine key={y} y={y} stroke="var(--chart-muted)" strokeDasharray="4 4" />)}
                            <Tooltip cursor={chartCursor} content={({ active, payload }) => {
                                const point = payload?.[0]?.payload as typeof last | undefined;
                                return active && point ? <div className={chartTooltipClass}>
                                    <p className="text-[11px] text-slate-500 dark:text-slate-400">{macroDate(point.date, lang)}</p>
                                    <p className="mt-1 flex justify-between gap-4">{labels[study]}<span className="font-semibold tabular-nums">{format(point.value)}</span></p>
                                    {point.signal !== undefined && <p className="mt-1 flex justify-between gap-4">{secondary}<span className="font-semibold tabular-nums">{format(point.signal)}</span></p>}
                                </div> : null;
                            }} />
                            {study === 'MACD' && <Bar dataKey="histogram" barSize={3} isAnimationActive={false}>
                                {rows.map(row => <Cell key={row.time} fill={(row.histogram ?? 0) >= 0 ? chartColors.positive : chartColors.negative} fillOpacity={0.5} />)}
                            </Bar>}
                            <Line type="linear" dataKey="value" dot={rows.length === 1} activeDot={activeDot} stroke={chartColors.primary} strokeWidth={2} isAnimationActive={false} />
                            {last.signal !== undefined && <Line type="linear" dataKey="signal" dot={rows.filter(row => row.signal !== undefined).length === 1} activeDot={activeDot} stroke={chartColors.warning} strokeWidth={2} isAnimationActive={false} />}
                        </ComposedChart>
                    </ResponsiveContainer>
                </div>
            </> : <p className="py-8 text-center text-sm text-slate-500">{copy.notEnoughHistory}</p>}
        </section>
    );
}

// Drawn from daily history only, so live quotes must not redraw it.
export default memo(TechnicalChart);
