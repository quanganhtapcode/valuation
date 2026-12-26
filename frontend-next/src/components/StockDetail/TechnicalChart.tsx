'use client';

import { useMemo, useState } from 'react';
import { CartesianGrid, Line, LineChart, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import { priceBars, studySeries, type PriceBar, type Study } from '@/lib/market/indicators';
import { useLanguage } from '@/contexts/LanguageContext';

const studies: Study[] = ['RSI', 'MA', 'MACD', 'ATR', 'Stoch', 'ROC'];
const labels = { RSI: 'RSI (14)', MA: 'SMA 20', MACD: 'MACD (12, 26)', ATR: 'ATR (14)', Stoch: 'Stoch %K (14)', ROC: 'ROC (12)' };
const guides = { RSI: [30, 70], MA: [], MACD: [0], ATR: [], Stoch: [20, 80], ROC: [0] };

export default function TechnicalChart({ history, weekly }: { history: readonly PriceBar[]; weekly: boolean }) {
    const { lang } = useLanguage();
    const vi = lang === 'vi';
    const [study, setStudy] = useState<Study>('RSI');
    const bars = useMemo(() => priceBars(history, weekly), [history, weekly]);
    const rows = useMemo(() => studySeries(bars, study).slice(-90), [bars, study]);
    const last = rows.at(-1);
    const bounded = study === 'RSI' || study === 'Stoch';
    const secondary = study === 'MA' ? 'SMA 50' : vi ? 'Tín hiệu (9)' : 'Signal (9)';
    const formatter = new Intl.NumberFormat(vi ? 'vi-VN' : 'en-US', { maximumFractionDigits: 2 });
    const format = (value: number) => formatter.format(value) + (study === 'ROC' ? '%' : '');
    const source = weekly
        ? (vi ? 'Theo tuần đến' : 'Weekly through')
        : (vi ? 'Theo ngày đến' : 'Daily through');

    return (
        <section className="min-w-0 rounded-xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900">
            <div className="flex flex-wrap items-center justify-between gap-3">
                <div role="group" aria-label={vi ? 'Chỉ báo' : 'Indicator'} className="flex flex-wrap gap-1">
                    {studies.map(id => (
                        <button type="button" key={id} aria-pressed={study === id} onClick={() => setStudy(id)}
                            className="rounded-md px-2 py-1.5 text-xs font-medium text-slate-500 hover:bg-slate-100 aria-pressed:bg-blue-50 aria-pressed:text-blue-700 dark:text-slate-400 dark:hover:bg-slate-800 dark:aria-pressed:bg-blue-500/15 dark:aria-pressed:text-blue-300 sm:px-3">
                            {id}
                        </button>
                    ))}
                </div>
                <span className="text-xs text-slate-500 dark:text-slate-400">{source} {bars.at(-1)?.time}</span>
            </div>
            {last ? <>
                <div aria-live="polite" className="my-3 flex flex-wrap gap-x-5 gap-y-1 text-sm tabular-nums">
                    <span className="text-blue-600 dark:text-blue-400">{labels[study]} <strong>{format(last.value)}</strong></span>
                    {last.signal !== undefined && <span className="text-amber-700 dark:text-amber-400">{secondary} <strong>{format(last.signal)}</strong></span>}
                </div>
                <div className="h-48 min-w-0 sm:h-60">
                    <ResponsiveContainer width="100%" height="100%" minWidth={0}>
                        <LineChart data={rows} margin={{ left: 10, top: 6, right: 4 }}>
                            <CartesianGrid vertical={false} stroke="currentColor" strokeOpacity={0.09} />
                            <XAxis dataKey="time" tickFormatter={time => time.slice(5)} minTickGap={32} tickLine={false} axisLine={false} fontSize={11} stroke="#94a3b8" />
                            <YAxis orientation="right" width={62} domain={bounded ? [0, 100] : ['auto', 'auto']} tickFormatter={format} tickLine={false} axisLine={false} fontSize={11} stroke="#94a3b8" />
                            {guides[study].map(y => <ReferenceLine key={y} y={y} stroke="#94a3b8" strokeDasharray="4 4" />)}
                            <Tooltip formatter={value => format(Number(value))} contentStyle={{ background: '#0f172a', color: '#fff', border: 0, borderRadius: 8, fontSize: 12 }} itemStyle={{ color: '#fff' }} />
                            <Line dataKey="value" name={labels[study]} dot={rows.length === 1} stroke="#3b82f6" strokeWidth={2} isAnimationActive={false} />
                            {last.signal !== undefined && <Line dataKey="signal" name={secondary} dot={rows.filter(row => row.signal !== undefined).length === 1} stroke="#d97706" strokeWidth={1.8} isAnimationActive={false} />}
                        </LineChart>
                    </ResponsiveContainer>
                </div>
            </> : <p className="py-8 text-center text-sm text-slate-500">{vi ? 'Chưa đủ lịch sử giá cho chỉ báo này.' : 'Insufficient price history for this indicator.'}</p>}
        </section>
    );
}
