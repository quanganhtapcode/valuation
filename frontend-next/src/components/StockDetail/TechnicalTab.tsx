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
import SegmentedControl from '@/components/ui/SegmentedControl';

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

type Tone = 'bull' | 'bear' | 'neutral';

const TONE_TEXT: Record<Tone, string> = {
    bull: 'text-emerald-700 dark:text-emerald-400',
    bear: 'text-rose-700 dark:text-rose-400',
    neutral: 'text-amber-700 dark:text-amber-400',
};
const TONE_FILL: Record<Tone, string> = { bull: 'fill-emerald-500', bear: 'fill-rose-500', neutral: 'fill-amber-400' };

/** Gauge segments, left to right. */
const SCALE = ['VERY_BAD', 'BAD', 'NEUTRAL', 'GOOD', 'VERY_GOOD'] as const;

/** Display order and names of the provider's indicators. */
const AVERAGES: Record<string, string> = {
    ...Object.fromEntries([10, 20, 30, 50, 100, 200].flatMap(days => [[`sma${days}`, `SMA (${days})`], [`ema${days}`, `EMA (${days})`]])),
    vwma20: 'VWMA (20)',
    ichimoku: 'Ichimoku (9, 26, 52, 26)',
};
const OSCILLATORS: Record<string, string> = {
    ao: 'AO',
    momentum: 'MOM (10)',
    rsi: 'RSI (14)',
    adx: 'ADX (14)',
    williamR: 'Williams %R (14)',
    commodity: 'CCI (20)',
    macd: 'MACD (12, 26)',
    stochasticK: 'Stochastic %K (14, 3, 3)',
    ultimateOscillator: 'UO (7, 14, 28)',
    stochasticRsi: 'Stochastic RSI (3, 3, 14, 14)',
};

function valueText(value: number | null | undefined): string {
    if (value === null || value === undefined || Number.isNaN(value)) return '-';
    const digits = Math.abs(value) >= 100 ? 0 : 1;
    return formatNumber(value, { minimumFractionDigits: digits, maximumFractionDigits: digits });
}

function ratingTone(rating?: TechnicalRating): Tone {
    const name = (rating || '').toUpperCase();
    if (/BUY|GOOD|BULL/.test(name)) return 'bull';
    if (/SELL|BAD|BEAR/.test(name)) return 'bear';
    return 'neutral';
}

function isStrong(rating: string): boolean {
    return /STRONG|VERY/.test(rating.toUpperCase());
}

function ratingLabel(rating: TechnicalRating, lang: Lang): string {
    if (!rating) return '—';
    const copy = localizedCopy[lang].components_StockDetail_TechnicalTab;
    const tone = ratingTone(rating);
    if (tone === 'bull') return isStrong(rating) ? copy.strongBuy : copy.buy;
    if (tone === 'bear') return isStrong(rating) ? copy.strongSell : copy.sell;
    return copy.neutral;
}

function formatDateTime(value: string | null | undefined, lang: Lang): string {
    if (!value) return '-';
    const d = new Date(value);
    if (Number.isNaN(d.getTime())) return value;
    return d.toLocaleString(translations[lang].overview.locale, { dateStyle: 'medium', timeStyle: 'short' });
}

const CARD = 'min-w-0 overflow-hidden rounded-xl border border-slate-200 bg-white dark:border-slate-800 dark:bg-slate-900';

/** Point on the dial, whose centre is (100, 100) in a 200 x 100 view box. */
function dialPoint(degrees: number, radius: number): [number, number] {
    const angle = degrees * Math.PI / 180;
    // Fixed precision keeps server and browser markup identical.
    return [Number((100 - radius * Math.cos(angle)).toFixed(2)), Number((100 - radius * Math.sin(angle)).toFixed(2))];
}

function segmentPath(index: number): string {
    const from = index * 36 + (index ? 0.7 : 0);
    const to = (index + 1) * 36 - (index < 4 ? 0.7 : 0);
    return `M${dialPoint(from, 100)} A100 100 0 0 1 ${dialPoint(to, 100)} L${dialPoint(to, 84)} A84 84 0 0 0 ${dialPoint(from, 84)}Z`;
}

interface GaugeData {
    rating?: TechnicalRating;
    values?: Record<string, number>;
}

function Gauge({ title, data, lang, main = false }: { title: string; data?: GaugeData; lang: Lang; main?: boolean }) {
    const copy = translations[lang].detail.technical;
    const tone = ratingTone(data?.rating);
    const step = tone === 'neutral' ? 0 : isStrong(data?.rating || '') ? 2 : 1;
    const active = data?.rating ? 2 + (tone === 'bear' ? -step : step) : -1;
    const counts = { bear: 0, neutral: 0, bull: 0 };
    for (const [key, value] of Object.entries(data?.values || {})) counts[ratingTone(key)] += Number(value) || 0;

    return (
        <div className={`min-w-0 text-center ${main ? 'order-first col-span-2 md:order-none md:col-span-1' : ''}`}>
            {/* The two smaller dials have no room for scale labels on phones. */}
            <div className={`mx-auto ${main ? 'max-w-72 px-14 pt-7 md:max-w-80 md:px-12' : 'max-w-36 px-2 pt-2 md:max-w-72 md:px-12 md:pt-7'}`}>
                <div className="relative">
                    <svg viewBox="0 0 200 100" className="block w-full" aria-hidden="true">
                        {SCALE.map((rating, index) => (
                            <path key={rating} d={segmentPath(index)}
                                className={index === active ? TONE_FILL[tone] : 'fill-slate-200 dark:fill-slate-700'} />
                        ))}
                        {active >= 0 && (
                            <path d="M9 100 L20 93.5 L20 106.5Z" transform={`rotate(${active * 36 + 18} 100 100)`}
                                className="fill-slate-900 stroke-white dark:fill-white dark:stroke-slate-900" strokeWidth="1.5" strokeLinejoin="round" />
                        )}
                    </svg>
                    {SCALE.map((rating, index) => {
                        const [x, y] = dialPoint(index * 36 + 18, 106);
                        const side = index < 2 ? '-100%' : index > 2 ? '0' : '-50%';
                        const edge = index === 0 || index === 4;
                        return (
                            <span key={rating} aria-hidden="true"
                                style={{ left: `${x / 2}%`, top: `${y}%`, transform: `translate(${side}, ${edge ? '-50%' : '-100%'})` }}
                                className={`absolute text-[11px] leading-tight ${edge ? 'w-min' : 'whitespace-nowrap'} ${lang === 'cn' && edge ? 'min-w-[2em]' : ''} ${main ? '' : 'hidden md:block'} ${index === active ? `font-semibold ${TONE_TEXT[tone]}` : 'text-slate-500 dark:text-slate-400'}`}>
                                {ratingLabel(rating, lang)}
                            </span>
                        );
                    })}
                    <strong className={`absolute inset-x-0 bottom-0 font-semibold leading-none ${main ? 'text-lg' : 'text-sm md:text-base'} ${data?.rating ? TONE_TEXT[tone] : 'text-slate-500'}`}>
                        {ratingLabel(data?.rating, lang)}
                    </strong>
                </div>
            </div>
            <h4 className="mt-3 text-sm font-semibold text-slate-900 dark:text-slate-100 md:text-base">{title}</h4>
            <dl className="mt-2 flex justify-center gap-3 sm:gap-5">
                {([['bear', copy.sell], ['neutral', copy.neutral], ['bull', copy.buy]] as const).map(([key, label]) => (
                    <div key={key}>
                        <dt className="whitespace-nowrap text-xs text-slate-500 dark:text-slate-400">{label}</dt>
                        <dd className="mt-0.5 text-base font-semibold tabular-nums text-slate-900 dark:text-slate-100">{counts[key]}</dd>
                    </div>
                ))}
            </dl>
        </div>
    );
}

function SignalTable({ title, rows, names, lang }: { title: string; rows: TechnicalSignal[]; names: Record<string, string>; lang: Lang }) {
    const copy = translations[lang].detail.technical;
    const order = Object.keys(names);
    const rank = (row: TechnicalSignal) => {
        const index = order.indexOf(row.name || '');
        return index < 0 ? order.length : index;
    };
    // Unrated rows are helper lines (MACD signal, stochastic %D), not signals.
    const signals = rows.filter(row => row.rating).sort((a, b) => rank(a) - rank(b));
    return (
        <div className={CARD}>
            <DataTable variant="compact">
                <thead>
                    <tr>
                        <th scope="col">{title}</th>
                        <th scope="col" className="text-right">{copy.value}</th>
                        <th scope="col" className="whitespace-nowrap text-right">{copy.assessment}</th>
                    </tr>
                </thead>
                <tbody>
                    {signals.map(row => (
                        <tr key={row.name}>
                            <th scope="row" className="font-medium text-slate-800 dark:text-slate-200">{names[row.name || ''] || row.name || '-'}</th>
                            <td className="whitespace-nowrap text-right text-slate-900 dark:text-slate-100">{valueText(row.value)}</td>
                            <td className={`whitespace-nowrap text-right font-medium ${TONE_TEXT[ratingTone(row.rating)]}`}>{ratingLabel(row.rating, lang)}</td>
                        </tr>
                    ))}
                </tbody>
            </DataTable>
        </div>
    );
}

function PivotTable({ pivot, lang }: { pivot: TechnicalPivot; lang: Lang }) {
    const rows = [
        ['S3', pivot.support3, pivot.fibSupport3],
        ['S2', pivot.support2, pivot.fibSupport2],
        ['S1', pivot.support1, pivot.fibSupport1],
        ['P', pivot.pivotPoint, pivot.pivotPoint],
        ['R1', pivot.resistance1, pivot.fibResistance1],
        ['R2', pivot.resistance2, pivot.fibResistance2],
        ['R3', pivot.resistance3, pivot.fibResistance3],
    ] as const;
    return (
        <div className={CARD}>
            <DataTable variant="compact">
                <thead>
                    <tr>
                        <th scope="col">Pivot</th>
                        <th scope="col" className="text-right">Classic</th>
                        <th scope="col" className="text-right">Fibonacci</th>
                    </tr>
                </thead>
                <tbody>
                    {rows.map(([level, classic, fibonacci]) => {
                        const color = level === 'P' ? 'font-semibold text-blue-600 dark:text-blue-400' : 'text-slate-900 dark:text-slate-100';
                        return (
                            <tr key={level}>
                                <th scope="row" className="font-medium text-slate-800 dark:text-slate-200">{level}</th>
                                <td className={`text-right ${color}`}>{valueText(classic)}</td>
                                <td className={`text-right ${color}`}>{valueText(fibonacci)}</td>
                            </tr>
                        );
                    })}
                </tbody>
            </DataTable>
            <p className="border-t border-slate-100 px-3 py-2.5 text-xs text-slate-500 dark:border-slate-800 dark:text-slate-400">
                {localizedCopy[lang].components_StockDetail_TechnicalTab.rResistanceSSupportPivotPivot}
            </p>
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
    const hasSignals = movingAverages.length > 0 || oscillators.length > 0;
    const price = currentPrice && currentPrice > 0 ? currentPrice : data?.price || history.at(-1)?.close;
    return (
        <div className="space-y-3 sm:space-y-5">
            <div className="flex w-full items-center justify-between gap-3">
                <div className="min-w-0">
                    <TableTitle>{copy.title}</TableTitle>
                    {data && (
                        <p className="mt-0.5 flex flex-wrap gap-x-3 text-xs text-slate-500 dark:text-slate-400">
                            <span>{copy.currentPrice}: <strong className="font-semibold tabular-nums text-slate-900 dark:text-slate-100">{valueText(price)}</strong></span>
                            <span>{dateText}</span>
                        </p>
                    )}
                </div>
                <SegmentedControl
                    className="shrink-0"
                    value={activeFrame}
                    onChange={setActiveFrame}
                    options={TIMEFRAMES.map(frame => {
                        const rating = frames[frame]?.data?.gaugeSummary?.rating;
                        return { id: frame, label: TIMEFRAME_LABELS[frame], hint: rating ? ratingLabel(rating, lang) : undefined };
                    })}
                    ariaLabel={localizedCopy[lang].components_StockDetail_TechnicalTab.timeframe}
                />
            </div>

            {loading && (
                <div className="grid gap-3 sm:gap-4 xl:grid-cols-[minmax(0,1fr)_18rem]">
                    <div className="h-72 animate-pulse rounded-xl bg-slate-100 dark:bg-slate-800" />
                    <div className="h-72 animate-pulse rounded-xl bg-slate-100 dark:bg-slate-800" />
                </div>
            )}

            {!loading && !data && (
                <p className={`${CARD} px-4 py-8 text-center text-sm text-slate-500 dark:text-slate-400`}>{copy.noTickerData}</p>
            )}

            {data && (
                <div className={`grid items-start gap-3 sm:gap-4 ${hasSignals && data.pivot ? 'xl:grid-cols-[minmax(0,1fr)_18rem]' : ''}`}>
                    {hasSignals && (
                        <div className="min-w-0 space-y-3 sm:space-y-4">
                            {data.gaugeSummary && (
                                <div className={`${CARD} grid grid-cols-2 items-end gap-x-2 gap-y-6 px-2 py-4 md:grid-cols-3 md:py-5`}>
                                    <Gauge title={copy.oscillators} data={data.gaugeOscillator} lang={lang} />
                                    <Gauge title={copy.summary} data={data.gaugeSummary} lang={lang} main />
                                    <Gauge title={copy.movingAverages} data={data.gaugeMovingAverage} lang={lang} />
                                </div>
                            )}
                            <div className="grid items-start gap-3 sm:gap-4 md:grid-cols-2">
                                {oscillators.length > 0 && <SignalTable title={copy.oscillators} rows={oscillators} names={OSCILLATORS} lang={lang} />}
                                {movingAverages.length > 0 && <SignalTable title={copy.movingAverages} rows={movingAverages} names={AVERAGES} lang={lang} />}
                            </div>
                        </div>
                    )}
                    {data.pivot && <PivotTable pivot={data.pivot} lang={lang} />}
                </div>
            )}

            {showChart && <TechnicalChart history={history} weekly={activeFrame === '1w'} />}
        </div>
    );
}
