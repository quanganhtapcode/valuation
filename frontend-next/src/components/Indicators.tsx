'use client';

import { useCallback, useEffect, useMemo, useRef, useState, type RefObject } from 'react';
import {
    HistogramSeries, LineSeries, LineStyle,
    type DataChangedScope, type IChartApi, type ISeriesApi, type MouseEventParams, type Time,
} from 'lightweight-charts';
import { useI18n } from '@/contexts/LanguageContext';
import { chartColors } from '@/lib/chartTheme';
import { localizedCopy } from '@/lib/i18n/copy';
import { bollinger, ema, macd, rsi, sma, type Point } from '@/lib/market/indicators';

export type IndicatorId = 'ma10' | 'ma20' | 'ma50' | 'ma200' | 'ema20' | 'ema50' | 'bollinger' | 'volume' | 'rsi' | 'macd';
type Copy = (typeof localizedCopy)[keyof typeof localizedCopy]['components_Indicators'];
type Points = Point<Time>[];
interface Line { label: string; color: string; points: Points; histogram?: boolean; dashed?: boolean }

const COLORS: Record<IndicatorId, string> = {
    ma10: '#d97706', ma20: '#0891b2', ma50: '#db2777', ma200: '#64748b', ema20: '#7c3aed', ema50: '#65a30d',
    bollinger: '#2563eb', volume: '#0d9488', rsi: '#7c3aed', macd: '#2563eb',
};
export const MA_IDS: readonly IndicatorId[] = ['ma10', 'ma20', 'ma50', 'ma200'];
export const ALL_IDS = Object.keys(COLORS) as IndicatorId[];
/** These need their own pane, and only one fits on a phone. */
const PANE_IDS: readonly IndicatorId[] = ['rsi', 'macd'];
const STORAGE_KEY = 'chart-indicators';

/** Sessions in an average's name, such as 50 for `ma50`. */
export const warmup = (id: IndicatorId) => Number(/\d+$/.exec(id)?.[0] ?? 0);

function name(id: IndicatorId, copy: Copy): string {
    return id === 'bollinger' ? 'Bollinger' : id === 'volume' ? copy.volume : id.toUpperCase();
}

function calculate(id: IndicatorId, points: Points, copy: Copy): Line[] {
    const color = COLORS[id];
    if (id === 'bollinger') {
        const bands = bollinger(points);
        return [
            { label: copy.upper, color, points: bands.upper },
            { label: 'BB', color, points: bands.middle, dashed: true },
            { label: copy.lower, color, points: bands.lower },
        ];
    }
    if (id === 'macd') {
        const { histogram, line, signal } = macd(points);
        return [
            { label: '', color, points: histogram, histogram: true },
            { label: 'MACD', color, points: line },
            { label: copy.signal, color: chartColors.warning, points: signal },
        ];
    }
    const values = id === 'rsi' ? rsi(points) : id === 'volume' ? sma(points, 20) : (id.startsWith('ema') ? ema : sma)(points, warmup(id));
    return [{ label: name(id, copy), color, points: values }];
}

function readSaved(): IndicatorId[] {
    try {
        const saved: unknown = JSON.parse(localStorage.getItem(STORAGE_KEY) ?? '[]');
        return Array.isArray(saved) ? ALL_IDS.filter(id => saved.includes(id)) : [];
    } catch {
        return [];
    }
}

function readPoints(series: ISeriesApi<'Area'> | ISeriesApi<'Candlestick'> | ISeriesApi<'Histogram'>): Points {
    return series.data().flatMap(bar => {
        const value = 'close' in bar ? bar.close : 'value' in bar ? bar.value : null;
        return typeof value === 'number' ? [{ time: bar.time, value }] : [];
    });
}

const barColor = (value: number) => value >= 0 ? 'rgba(34,197,94,0.5)' : 'rgba(239,68,68,0.5)';

export interface IndicatorValue { id: IndicatorId; label: string; color: string; value: number }

/**
 * Draws the chosen indicators and follows the chart's history and live updates.
 * Call it before the effect that creates the chart, so its cleanup runs while the chart still exists.
 */
export function useIndicators(
    chartRef: RefObject<IChartApi | null>,
    priceRef: RefObject<ISeriesApi<'Area'> | ISeriesApi<'Candlestick'> | null>,
    volumeRef: RefObject<ISeriesApi<'Histogram'> | null>,
    available: readonly IndicatorId[],
) {
    const { lang } = useI18n();
    const [selected, setSelected] = useState<IndicatorId[]>([]);
    const active = useMemo(() => available.filter(id => selected.includes(id)), [available, selected]);
    const drawnRef = useRef<(Omit<IndicatorValue, 'value'> & { series: ISeriesApi<'Line'> })[]>([]);

    // Read after mount: the chart must exist and server HTML has no saved choice.
    useEffect(() => { queueMicrotask(() => setSelected(readSaved())); }, []);

    useEffect(() => {
        const chart = chartRef.current;
        const price = priceRef.current;
        const volume = volumeRef.current;
        if (!chart || !price || !volume || !active.length) return;
        const copy = localizedCopy[lang].components_Indicators;
        const added: (ISeriesApi<'Line'> | ISeriesApi<'Histogram'>)[] = [];
        const cleanups: (() => void)[] = [];

        for (const id of active) {
            const source = id === 'volume' ? volume : price;
            const pane = PANE_IDS.includes(id) ? 1 : 0;
            const digits = pane === 1 ? { type: 'price' as const, precision: 1, minMove: 0.1 } : undefined;
            const series = calculate(id, [], copy).map(line => {
                const common = { priceLineVisible: false, lastValueVisible: pane === 1 && !line.histogram, ...(digits && { priceFormat: digits }) };
                if (line.histogram) return chart.addSeries(HistogramSeries, common, pane);
                const drawn = chart.addSeries(LineSeries, {
                    ...common, color: line.color, lineWidth: 1, crosshairMarkerVisible: false,
                    lineStyle: line.dashed ? LineStyle.Dashed : LineStyle.Solid,
                    // The empty scale id is the volume bars' own scale.
                    ...(id === 'volume' && { priceScaleId: '' }),
                    ...(id === 'rsi' && { autoscaleInfoProvider: () => ({ priceRange: { minValue: 0, maxValue: 100 } }) }),
                }, pane);
                drawnRef.current.push({ id, label: line.label, color: line.color, series: drawn });
                return drawn;
            });
            added.push(...series);
            if (id === 'rsi') {
                for (const level of [70, 30]) series[0].createPriceLine({ price: level, color: '#94a3b8', lineWidth: 1, lineStyle: LineStyle.Dotted, axisLabelVisible: false });
            }
            const draw = (scope: DataChangedScope) => {
                calculate(id, readPoints(source), copy).forEach((line, index) => {
                    const points = line.histogram ? line.points.map(point => ({ ...point, color: barColor(point.value) })) : line.points;
                    // A live quote changes the latest session only.
                    if (scope === 'full') series[index].setData(points);
                    else if (points.length) series[index].update(points[points.length - 1]);
                });
            };
            draw('full');
            source.subscribeDataChanged(draw);
            cleanups.push(() => source.unsubscribeDataChanged(draw));
        }
        chart.panes()[1]?.setStretchFactor(0.35 * chart.panes()[0].getStretchFactor());

        return () => {
            cleanups.forEach(cleanup => cleanup());
            added.forEach(series => chart.removeSeries(series));
            drawnRef.current = [];
        };
    }, [chartRef, priceRef, volumeRef, active, lang]);

    const toggle = useCallback((id: IndicatorId) => {
        const next = ALL_IDS.filter(item => {
            if (item === id) return !selected.includes(id);
            return selected.includes(item) && !(PANE_IDS.includes(id) && PANE_IDS.includes(item));
        });
        setSelected(next);
        try { localStorage.setItem(STORAGE_KEY, JSON.stringify(next)); } catch { /* Private mode: keep the choice for this visit. */ }
    }, [selected]);

    /** Values under the crosshair, for the chart's own tooltip. */
    const read = useCallback((param: MouseEventParams): IndicatorValue[] => drawnRef.current.flatMap(({ series, ...line }) => {
        const point = param.seriesData.get(series);
        return point && 'value' in point ? [{ ...line, value: point.value }] : [];
    }), []);

    return { active, toggle, read };
}

/** One small button that opens the list of indicators. */
export function IndicatorMenu({ ids, active, onToggle, label, align = 'left' }: {
    ids: readonly IndicatorId[]; active: readonly IndicatorId[]; onToggle: (id: IndicatorId) => void; label?: string; align?: 'left' | 'right';
}) {
    const { lang } = useI18n();
    const copy = localizedCopy[lang].components_Indicators;
    const [open, setOpen] = useState(false);
    const rootRef = useRef<HTMLDivElement>(null);

    useEffect(() => {
        if (!open) return;
        const closeOutside = (event: PointerEvent) => { if (!rootRef.current?.contains(event.target as Node)) setOpen(false); };
        const closeOnEscape = (event: KeyboardEvent) => { if (event.key === 'Escape') setOpen(false); };
        document.addEventListener('pointerdown', closeOutside);
        document.addEventListener('keydown', closeOnEscape);
        return () => {
            document.removeEventListener('pointerdown', closeOutside);
            document.removeEventListener('keydown', closeOnEscape);
        };
    }, [open]);

    return (
        <div ref={rootRef} className="relative">
            <button type="button" aria-expanded={open} aria-label={copy.label} onClick={() => setOpen(!open)}
                className={`rounded-lg border px-2.5 py-1.5 text-[11px] font-semibold transition-colors ${active.length
                    ? 'border-blue-200 bg-blue-50 text-blue-600 dark:border-blue-500/30 dark:bg-blue-500/10 dark:text-blue-400'
                    : 'border-gray-100 bg-gray-50 text-gray-500 hover:text-gray-700 dark:border-gray-700/60 dark:bg-gray-800 dark:text-gray-400 dark:hover:text-gray-200'}`}>
                {label ?? copy.label}
            </button>
            {open && (
                <div role="group" aria-label={copy.label}
                    className={`absolute top-full z-40 mt-1 grid rounded-lg border border-slate-200 bg-white p-1 shadow-lg dark:border-slate-700 dark:bg-slate-900 ${align === 'right' ? 'right-0' : 'left-0'} ${ids.length > 4 ? 'w-64 grid-cols-2' : 'w-28'}`}>
                    {ids.map(id => {
                        const pressed = active.includes(id);
                        const hint = copy.hints[id.replace(/\d+$/, '') as keyof Copy['hints']];
                        return (
                            <button key={id} type="button" aria-pressed={pressed} onClick={() => onToggle(id)} title={hint.replace('{count}', String(warmup(id)))}
                                className={`flex h-9 items-center gap-2 rounded-md px-2 text-left text-xs hover:bg-slate-100 dark:hover:bg-slate-800 ${pressed
                                    ? 'font-semibold text-slate-900 dark:text-slate-100' : 'font-medium text-slate-500 dark:text-slate-400'}`}>
                                <span aria-hidden="true" className={`h-0.5 w-3 shrink-0 rounded ${pressed ? '' : 'opacity-40'}`} style={{ backgroundColor: COLORS[id] }} />
                                {name(id, copy)}
                                {pressed && <span aria-hidden="true" className="ml-auto text-blue-600 dark:text-blue-400">✓</span>}
                            </button>
                        );
                    })}
                </div>
            )}
        </div>
    );
}

/** Colour key for the lines being shown. */
export function IndicatorLegend({ active }: { active: readonly IndicatorId[] }) {
    const { lang } = useI18n();
    return active.map(id => (
        <span key={id} className="flex items-center gap-1 whitespace-nowrap text-[11px] text-slate-500 dark:text-slate-400">
            <span aria-hidden="true" className="h-0.5 w-3 rounded" style={{ backgroundColor: COLORS[id] }} />
            {name(id, localizedCopy[lang].components_Indicators)}
        </span>
    ));
}
