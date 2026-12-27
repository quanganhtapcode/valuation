'use client';

import { DataTable, TableTitle } from '@/components/ui/DataTable';
import { localizedCopy } from '@/lib/i18n/copy';
import { fetchStockTechnical, type TechnicalApiResponse, type TechnicalPivot, type TechnicalRating, type TechnicalSignal, type TechnicalTimeframe } from '@/lib/stock/technical';
import { useEffect, useState } from 'react';
import { formatNumber } from '@/lib/api';
import { useLanguage } from '@/contexts/LanguageContext';
import type { Lang } from '@/lib/i18n/translations';
import { translations } from '@/lib/i18n/translations';
import TechnicalChart from './TechnicalChart';
import type { PriceBar } from '@/lib/market/indicators';
import type { HistoryPeriod } from '@/lib/stock/navigationData';
import { StockTabDropdown } from './StockTabControls';

const TIMEFRAMES: TechnicalTimeframe[] = ['1h', '1d', '1w'];

const TIMEFRAME_LABELS: Record<TechnicalTimeframe, string> = {
    '1h': '1H',
    '1d': '1D',
    '1w': '1W',
};

interface TechnicalTabProps {
    symbol: string;
    history: readonly PriceBar[];
    currentPrice?: number;
    dailyTechnical?: TechnicalApiResponse | null;
    onLoadHistory: (target: HistoryPeriod) => void;
}

const OTHER_TIMEFRAMES = ['1h', '1w'] as const;
type SnapshotState = { symbol: string; frames: Partial<Record<TechnicalTimeframe, TechnicalApiResponse | null>> };

function valueText(value: number | null | undefined): string {
    if (value === null || value === undefined || Number.isNaN(value)) return '-';
    return formatNumber(value, { maximumFractionDigits: value >= 1000 ? 0 : 2 });
}

function ratingBadgeClass(rating?: TechnicalRating): string {
    const n = (rating || '').toString().toUpperCase();
    if (n.includes('BUY') || n.includes('GOOD') || n.includes('BULL') || n.includes('VERY_GOOD'))
        return 'bg-emerald-50 text-emerald-700 ring-1 ring-inset ring-emerald-600/20 dark:bg-emerald-400/10 dark:text-emerald-400 dark:ring-emerald-400/20';
    if (n.includes('SELL') || n.includes('BAD') || n.includes('BEAR') || n.includes('VERY_BAD'))
        return 'bg-red-50 text-red-700 ring-1 ring-inset ring-red-600/20 dark:bg-red-400/10 dark:text-red-400 dark:ring-red-400/20';
    if (n.includes('NEUTRAL'))
        return 'bg-gray-100 text-gray-600 ring-1 ring-inset ring-gray-600/20 dark:bg-gray-400/10 dark:text-gray-400 dark:ring-gray-400/20';
    return 'bg-amber-50 text-amber-700 ring-1 ring-inset ring-amber-600/20 dark:bg-amber-400/10 dark:text-amber-400 dark:ring-amber-400/20';
}

function ratingLabel(rating: TechnicalRating, lang: Lang): string {
    if (!rating) return '—';
    const n = rating.toUpperCase();
    const strong = n.includes('STRONG') || n.includes('VERY');
    const tone = ratingTone(rating);
    if (tone === 'bull') return strong ? localizedCopy[lang].components_StockDetail_TechnicalTab.strongBuy : localizedCopy[lang].components_StockDetail_TechnicalTab.buy;
    if (tone === 'bear') return strong ? localizedCopy[lang].components_StockDetail_TechnicalTab.strongSell : localizedCopy[lang].components_StockDetail_TechnicalTab.sell;
    if (n.includes('NEUTRAL')) return localizedCopy[lang].components_StockDetail_TechnicalTab.neutral;
    return rating.replaceAll('_', ' ');
}

function formatDateTime(value: string | null | undefined, lang: Lang): string {
    if (!value) return '-';
    const d = new Date(value);
    if (Number.isNaN(d.getTime())) return value;
    return d.toLocaleString(translations[lang].overview.locale, { dateStyle: 'medium', timeStyle: 'short' });
}

function ratingTone(rating?: TechnicalRating): 'bull' | 'bear' | 'neutral' {
    const n = (rating || '').toString().toUpperCase();
    if (n.includes('BUY') || n.includes('GOOD') || n.includes('BULL') || n.includes('VERY_GOOD')) return 'bull';
    if (n.includes('SELL') || n.includes('BAD') || n.includes('BEAR') || n.includes('VERY_BAD')) return 'bear';
    return 'neutral';
}

function bucketType(label: string): 'buy' | 'sell' | 'neutral' {
    const n = label.toUpperCase();
    if (n.includes('BUY') || n.includes('GOOD') || n.includes('BULL')) return 'buy';
    if (n.includes('SELL') || n.includes('BAD') || n.includes('BEAR')) return 'sell';
    return 'neutral';
}

function DistributionBar({ buy, neutral, sell }: { buy: number; neutral: number; sell: number }) {
    const total = buy + neutral + sell || 1;
    const buyWidth = (buy / total) * 100;
    const neutralWidth = (neutral / total) * 100;
    const sellWidth = (sell / total) * 100;

    return (
        <div className="overflow-hidden rounded-full bg-slate-100 dark:bg-slate-800 h-1.5 lg:h-2.5">
            <div className="flex h-full w-full">
                <div className="bg-emerald-500" style={{ width: `${buyWidth}%` }} />
                <div className="bg-slate-400 dark:bg-slate-500" style={{ width: `${neutralWidth}%` }} />
                <div className="bg-rose-500" style={{ width: `${sellWidth}%` }} />
            </div>
        </div>
    );
}

function GaugeCard({ title, data, lang }: { title: string; data?: { rating?: TechnicalRating; values?: Record<string, number> }; lang: Lang }) {
    const copy = translations[lang].detail.technical;
    const entries = Object.entries(data?.values || {});
    const ratingText = ratingLabel(data?.rating, lang);
    const buy = entries.reduce((acc, [key, value]) => acc + (bucketType(key) === 'buy' ? Number(value || 0) : 0), 0);
    const sell = entries.reduce((acc, [key, value]) => acc + (bucketType(key) === 'sell' ? Number(value || 0) : 0), 0);
    const neutral = entries.reduce((acc, [key, value]) => acc + (bucketType(key) === 'neutral' ? Number(value || 0) : 0), 0);
    const totalSignals = buy + sell + neutral;
    const hasOnlyBucketEntries = entries.length > 0 && entries.every(([key]) => {
        const n = key.toUpperCase();
        return n.includes('BUY') || n.includes('SELL') || n.includes('NEUTRAL') || n.includes('GOOD') || n.includes('BAD') || n.includes('BULL') || n.includes('BEAR');
    });

    return (
        <div className="min-w-0 px-4 py-2.5 lg:rounded-xl lg:border lg:border-slate-200 lg:bg-white lg:p-5 lg:dark:border-slate-800 lg:dark:bg-slate-900">
            <div className="flex items-center justify-between gap-3 lg:items-start">
                <p className="text-sm font-medium text-slate-600 dark:text-slate-300">{title}</p>
                <span className="ml-auto flex gap-2 text-xs font-medium tabular-nums lg:hidden">
                    <span className="text-emerald-700 dark:text-emerald-400"><span className="sr-only">{copy.buy}: </span>{buy}</span>
                    <span className="text-slate-500 dark:text-slate-400"><span className="sr-only">{copy.neutral}: </span>{neutral}</span>
                    <span className="text-rose-700 dark:text-rose-400"><span className="sr-only">{copy.sell}: </span>{sell}</span>
                </span>
                <span className={`rounded-md px-2 py-0.5 text-xs font-semibold lg:px-3 lg:py-1 lg:text-sm ${ratingBadgeClass(data?.rating)}`}>
                    {ratingText}
                </span>
            </div>

            <div className="mt-2 space-y-2.5 lg:mt-3">
                <DistributionBar buy={buy} neutral={neutral} sell={sell} />
                <div className="hidden flex-wrap items-center gap-3 text-sm lg:flex">
                    <span className="rounded-md bg-emerald-50 px-2 py-1 text-emerald-700 dark:bg-emerald-500/10 dark:text-emerald-300">{copy.buy}: {buy}</span>
                    <span className="rounded-md bg-slate-100 px-2 py-1 text-slate-600 dark:bg-slate-800 dark:text-slate-300">{copy.neutral}: {neutral}</span>
                    <span className="rounded-md bg-rose-50 px-2 py-1 text-rose-700 dark:bg-rose-500/10 dark:text-rose-300">{copy.sell}: {sell}</span>
                    {totalSignals > 0 && (
                        <span className="ml-auto text-slate-500 dark:text-slate-400">{totalSignals} {copy.signals}</span>
                    )}
                </div>
                {entries.length > 0 && !hasOnlyBucketEntries && (
                    <div className="flex flex-wrap gap-1.5 pt-1">
                        {entries.map(([key, value]) => (
                            <span key={key} className="inline-flex items-center gap-1 rounded-full border border-slate-200 bg-slate-50 px-2 py-0.5 text-[11px] text-slate-600 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-300">
                                <span className="font-medium">{key}</span>
                                <span className="font-semibold tabular-nums">{value}</span>
                            </span>
                        ))}
                    </div>
                )}
            </div>
        </div>
    );
}

function SignalTable({ title, rows, lang }: { title: string; rows: TechnicalSignal[]; lang: Lang }) {
    const copy = translations[lang].detail.technical;
    return (
        <details className="min-w-0 rounded-xl border border-slate-200 bg-white shadow-sm dark:border-slate-800 dark:bg-slate-900">
            <summary className="cursor-pointer px-4 py-3 text-sm font-medium text-slate-800 dark:text-slate-200">
                {title}
                <span className="ml-2 text-xs text-slate-500 dark:text-slate-400">{rows.length}</span>
            </summary>
            <div className="overflow-x-auto">
            <DataTable variant="compact" className="text-left">
                <thead>
                    <tr>
                        <th>{copy.indicator}</th>
                        <th className="text-right">{copy.value}</th>
                        <th className="text-right">{copy.assessment}</th>
                    </tr>
                </thead>
                <tbody>
                    {rows.length > 0 ? rows.map((row, index) => (
                        <tr key={`${row.name || 'signal'}-${index}`} className="border-t border-gray-100 dark:border-gray-800">
                            <td className="font-medium text-gray-700 dark:text-gray-200">{row.name || '-'}</td>
                            <td className="whitespace-nowrap text-right text-gray-900 dark:text-gray-100">{valueText(row.value)}</td>
                            <td className="whitespace-nowrap text-right">
                                <span className={`inline-flex whitespace-nowrap rounded-md px-2 py-1 text-xs font-semibold ${ratingBadgeClass(row.rating)}`}>
                                    {ratingLabel(row.rating, lang)}
                                </span>
                            </td>
                        </tr>
                    )) : (
                        <tr>
                            <td colSpan={3} className="px-4 py-8 text-center text-sm text-gray-500 dark:text-gray-400">{copy.noData}</td>
                        </tr>
                    )}
                </tbody>
            </DataTable>
            </div>
        </details>
    );
}

function PivotGrid({ pivot, lang }: { pivot?: TechnicalPivot; lang: Lang }) {
    const [open, setOpen] = useState(false);
    const copy = translations[lang].detail.technical;
    const classicRows: Array<{ label: string; value?: number | null; cls: string }> = [
        { label: 'R3', value: pivot?.resistance3, cls: 'bg-rose-50 text-rose-700 dark:bg-rose-500/10 dark:text-rose-300' },
        { label: 'R2', value: pivot?.resistance2, cls: 'bg-rose-50 text-rose-700 dark:bg-rose-500/10 dark:text-rose-300' },
        { label: 'R1', value: pivot?.resistance1, cls: 'bg-rose-50 text-rose-700 dark:bg-rose-500/10 dark:text-rose-300' },
        { label: 'Pivot', value: pivot?.pivotPoint, cls: 'bg-amber-50 text-amber-700 dark:bg-amber-500/10 dark:text-amber-300' },
        { label: 'S1', value: pivot?.support1, cls: 'bg-emerald-50 text-emerald-700 dark:bg-emerald-500/10 dark:text-emerald-300' },
        { label: 'S2', value: pivot?.support2, cls: 'bg-emerald-50 text-emerald-700 dark:bg-emerald-500/10 dark:text-emerald-300' },
        { label: 'S3', value: pivot?.support3, cls: 'bg-emerald-50 text-emerald-700 dark:bg-emerald-500/10 dark:text-emerald-300' },
    ];

    const fibonacciRows: Array<{ label: string; value?: number | null; cls: string }> = [
        { label: 'Fib R1', value: pivot?.fibResistance1, cls: 'bg-rose-50 text-rose-700 dark:bg-rose-500/10 dark:text-rose-300' },
        { label: 'Fib R2', value: pivot?.fibResistance2, cls: 'bg-rose-50 text-rose-700 dark:bg-rose-500/10 dark:text-rose-300' },
        { label: 'Fib R3', value: pivot?.fibResistance3, cls: 'bg-rose-50 text-rose-700 dark:bg-rose-500/10 dark:text-rose-300' },
        { label: 'Fib S1', value: pivot?.fibSupport1, cls: 'bg-emerald-50 text-emerald-700 dark:bg-emerald-500/10 dark:text-emerald-300' },
        { label: 'Fib S2', value: pivot?.fibSupport2, cls: 'bg-emerald-50 text-emerald-700 dark:bg-emerald-500/10 dark:text-emerald-300' },
        { label: 'Fib S3', value: pivot?.fibSupport3, cls: 'bg-emerald-50 text-emerald-700 dark:bg-emerald-500/10 dark:text-emerald-300' },
    ];

    return (
        <div className="rounded-xl border border-slate-200 bg-white shadow-sm dark:border-slate-800 dark:bg-slate-900 sm:p-4">
            <button type="button" aria-expanded={open} aria-controls="pivot-levels" onClick={() => setOpen(value => !value)}
                className="flex w-full items-center gap-2 px-4 py-3 text-left text-sm font-medium text-slate-800 dark:text-slate-200 sm:hidden">
                <span aria-hidden="true" className={`text-[10px] ${open ? 'rotate-90' : ''}`}>▶</span>
                Pivot
                <span className="ml-auto flex gap-3 text-xs font-normal tabular-nums">
                    <span className="text-emerald-700 dark:text-emerald-400">S1 {valueText(pivot?.support1)}</span>
                    <span className="text-rose-700 dark:text-rose-400">R1 {valueText(pivot?.resistance1)}</span>
                </span>
            </button>
            <div className="mb-3 hidden sm:block">
                <TableTitle as="h4">{copy.pivotLevels}</TableTitle>
                <p className="mt-0.5 text-xs text-slate-500 dark:text-slate-400">{copy.pivotSubtitle}</p>
            </div>

            <div id="pivot-levels" className={`${open ? 'px-4 pb-4' : 'hidden'} overflow-x-auto sm:block sm:p-0`}>
                <DataTable variant="compact">
                    <thead>
                        <tr><th className="text-left">{localizedCopy[lang].components_StockDetail_TechnicalTab.level}</th><th className="text-right">Classic</th><th className="text-right">Fibonacci</th></tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                        {classicRows.map(row => (
                            <tr key={row.label} className={row.label === 'Pivot' ? 'bg-slate-50 dark:bg-slate-800' : ''}>
                                <th scope="row" className={`text-left font-semibold ${row.label.startsWith('R') ? 'text-rose-700 dark:text-rose-400' : row.label.startsWith('S') ? 'text-emerald-700 dark:text-emerald-400' : 'text-slate-700 dark:text-slate-200'}`}>{row.label}</th>
                                <td className="text-right text-slate-900 dark:text-slate-100">{valueText(row.value)}</td>
                                <td className="text-right text-slate-900 dark:text-slate-100">{valueText(fibonacciRows.find(fib => fib.label === `Fib ${row.label}`)?.value)}</td>
                            </tr>
                        ))}
                    </tbody>
                </DataTable>
                <p className="mt-3 text-sm text-slate-500 dark:text-slate-400">{localizedCopy[lang].components_StockDetail_TechnicalTab.rResistanceSSupportPivotPivot}</p>
            </div>
        </div>
    );
}

export default function TechnicalTab({ symbol, dailyTechnical, history, currentPrice, onLoadHistory }: TechnicalTabProps) {
    const { lang } = useLanguage();
    const copy = translations[lang].detail.technical;
    const [activeFrame, setActiveFrame] = useState<TechnicalTimeframe>('1d');
    const [snapshots, setSnapshots] = useState<SnapshotState>();

    useEffect(() => {
        if (!symbol) return;
        const controller = new AbortController();

        for (const frame of OTHER_TIMEFRAMES) {
            void fetchStockTechnical(symbol, frame, controller.signal)
                .catch(() => null)
                .then((snapshot) => {
                    if (controller.signal.aborted) return;
                    setSnapshots((previous) => ({
                        symbol,
                        frames: { ...(previous?.symbol === symbol ? previous.frames : {}), [frame]: snapshot },
                    }));
                });
        }

        return () => controller.abort();
    }, [symbol]);

    // One year holds only about 52 weekly bars, too few for a weekly SMA 50.
    useEffect(() => {
        if (activeFrame === '1w') onLoadHistory('2Y');
    }, [activeFrame, onLoadHistory]);

    const frames = { ...(snapshots?.symbol === symbol ? snapshots.frames : {}), '1d': dailyTechnical };
    const current = frames[activeFrame];
    const showChart = activeFrame !== '1h' && history.length > 0;
    const loading = current === undefined;
    const data = current?.data;
    const movingAverages = data?.movingAverages || [];
    const oscillators = data?.oscillators || [];
    const dateText = data && `${data.sessionDate ? translations[lang].detail.aiInsight.pivotSession : copy.updated}: ${data.sessionDate || formatDateTime(data.matchTime || current?.fetched_at_utc || current?.serverDateTime, lang)}`;
    return (
        <div className="space-y-3 sm:space-y-5">
            {/* Header */}
            <div className="flex w-full items-center justify-between gap-3">
                <div>
                    <TableTitle>{copy.title}</TableTitle>
                    {dateText && <p className="mt-0.5 text-xs text-slate-500 dark:text-slate-400 sm:hidden">{dateText}</p>}
                </div>
                <div className="flex shrink-0 gap-2">
                    <StockTabDropdown
                        align="right"
                        label={TIMEFRAME_LABELS[activeFrame]}
                        value={activeFrame}
                        onChange={(frame) => setActiveFrame(frame as TechnicalTimeframe)}
                        options={TIMEFRAMES.map((frame) => {
                            const rating = frames[frame]?.data?.gaugeSummary?.rating;
                            return {
                                id: frame,
                                label: (
                                    <span className="flex items-center justify-between gap-3">
                                        {TIMEFRAME_LABELS[frame]}
                                        {rating ? <span className="text-[10px] capitalize opacity-70">{ratingLabel(rating, lang)}</span> : null}
                                    </span>
                                ),
                            };
                        })}
                        ariaLabel={localizedCopy[lang].components_StockDetail_TechnicalTab.timeframe}
                    />
                </div>
            </div>

            {/* Loading */}
            {loading && !showChart && (
                <div className="grid gap-4 lg:grid-cols-3">
                    <div className="h-10 animate-pulse rounded-tremor-default lg:h-28 bg-gray-100 dark:bg-gray-800" />
                    <div className="h-10 animate-pulse rounded-tremor-default lg:h-28 bg-gray-100 dark:bg-gray-800" />
                    <div className="h-10 animate-pulse rounded-tremor-default lg:h-28 bg-gray-100 dark:bg-gray-800" />
                </div>
            )}

            {/* Error */}
            {!loading && !data && !showChart && (
                <div className="rounded-tremor-default border border-gray-200 bg-white dark:border-gray-800 dark:bg-gray-900">
                    <p className="px-4 py-8 text-center text-sm text-gray-500 dark:text-gray-400">{copy.noTickerData}</p>
                </div>
            )}

            {/* Data */}
            {!loading && data && (
                <div className="space-y-4">
                    <div className="hidden flex-wrap items-center justify-between gap-x-6 gap-y-2 rounded-xl border border-slate-200 bg-white px-4 py-3 text-sm dark:border-slate-800 dark:bg-slate-900 sm:flex">
                        <p className="text-slate-500 dark:text-slate-400">{copy.currentPrice}<strong className="ml-2 text-lg font-semibold tabular-nums text-slate-900 dark:text-slate-100">{valueText(currentPrice && currentPrice > 0 ? currentPrice : data.price || history.at(-1)?.close)}</strong></p>
                        <p className="text-slate-500 dark:text-slate-400">{dateText}</p>
                    </div>

                    {data.gaugeSummary && <div className="max-lg:divide-y max-lg:divide-slate-100 max-lg:rounded-xl max-lg:border max-lg:border-slate-200 max-lg:bg-white max-lg:dark:divide-slate-800 max-lg:dark:border-slate-800 max-lg:dark:bg-slate-900 lg:grid lg:grid-cols-3 lg:gap-4">
                        <GaugeCard title={copy.summary} data={data.gaugeSummary} lang={lang} />
                        <GaugeCard title={copy.movingAverages} data={data.gaugeMovingAverage} lang={lang} />
                        <GaugeCard title={copy.oscillators} data={data.gaugeOscillator} lang={lang} />
                    </div>}
                </div>
            )}
            {showChart && <TechnicalChart history={history} weekly={activeFrame === '1w'} />}
            {(movingAverages.length > 0 || oscillators.length > 0) && <div className="grid gap-3 sm:gap-4 xl:grid-cols-2">
                {movingAverages.length > 0 && <SignalTable title={copy.movingAverages} rows={movingAverages} lang={lang} />}
                {oscillators.length > 0 && <SignalTable title={copy.oscillators} rows={oscillators} lang={lang} />}
            </div>}
            {data?.pivot && <PivotGrid pivot={data.pivot} lang={lang} />}
        </div>
    );
}
