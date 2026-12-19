'use client';


import { localizedCopy } from '@/lib/localizedCopy';
import { apiFetch } from '@/lib/apiFetch';

import { useCallback, useEffect, useState } from 'react';
import dynamic from 'next/dynamic';
import { API } from '@/lib/api';
import type { MacroSeries } from '@/components/Macro/MacroHistoryModal';
import { macroDate } from '@/components/Macro/macroData';
import { getFFWS, FFPrice } from '@/lib/ffWS';
import { useLanguage } from '@/contexts/LanguageContext';
import { translations } from '@/lib/translations';
import TradingViewForexTable from '@/components/Macro/TradingViewForexTable';
import {
    FF_ALL_INDEX_CHANNELS,
    FF_AMERICAS_CHANNELS,
    FF_ASIA_CHANNELS,
    FF_EUROPE_CHANNELS,
    FF_FOREX_CHANNELS,
    RATES_REFRESH_MS,
    TV_CONFIGS,
    VIETNAM_SUBTABS,
    VIETNAM_TAB_TV,
    fmtUsdChange,
    fmtUsdPrice,
    fmtVndChange,
    fmtVndPrice,
    type FFCardDef,
    type PricePoint,
    type RateItem,
    type RatesData,
    type VietnamSubTabId,
} from './config';

const SPARKLINE_POINTS = 24;

const MacroHistoryModal = dynamic(() => import('@/components/Macro/MacroHistoryModal'), { ssr: false });

const MACRO_LABELS_EN: Record<string, string> = {
    'ECONOMICS:VNINBR': 'Overnight interbank rate', 'ECONOMICS:VNINTR': 'Policy interest rate', 'ECONOMICS:VNDIR': 'Deposit interest rate',
    'ECONOMICS:VNGDPYY': 'GDP growth (YoY)', 'ECONOMICS:VNGDPCP': 'Real GDP (quarterly)', 'ECONOMICS:VNGDPS': 'GDP – services',
    'ECONOMICS:VNGDPMAN': 'GDP – industry', 'ECONOMICS:VNGDPA': 'GDP – agriculture', 'ECONOMICS:VNGDPPC': 'GDP per capita',
    'ECONOMICS:VNGNP': 'GNP', 'ECONOMICS:VNGFCF': 'Fixed asset investment', 'ECONOMICS:VNIRYY': 'Inflation (YoY)',
    'ECONOMICS:VNCPI': 'Consumer price index (CPI)', 'ECONOMICS:VNFI': 'Food inflation', 'ECONOMICS:VNCIR': 'Core inflation',
    'ECONOMICS:VNGASP': 'Fuel price', 'ECONOMICS:VNFER': 'Foreign exchange reserves', 'ECONOMICS:VNM2': 'Money supply M2',
    'ECONOMICS:VNEXP': 'Exports', 'ECONOMICS:VNIMP': 'Imports', 'ECONOMICS:VNBOT': 'Trade balance',
    'ECONOMICS:VNFDI': 'Foreign direct investment (FDI)', 'ECONOMICS:VNUR': 'Unemployment rate', 'ECONOMICS:VNWAG': 'Average wage',
    'ECONOMICS:VNMW': 'Minimum wage', 'ECONOMICS:VNPOP': 'Population', 'ECONOMICS:VNIPYY': 'Industrial production (YoY)',
    'ECONOMICS:VNRSYY': 'Retail sales (YoY)',
};

function macroLabel(symbol: string, vietnamese: string, lang: 'vi' | 'en') {
    return lang === 'en' ? (MACRO_LABELS_EN[symbol] ?? vietnamese) : vietnamese;
}

function macroUnit(unit: string, lang: 'vi' | 'en') {
    if (lang === 'vi') return unit;
    return unit
        .replaceAll('nghìn tỷ ₫', 'trillion VND')
        .replaceAll('triệu ₫/tháng', 'million VND/month')
        .replaceAll('triệu người', 'million people')
        .replaceAll('tỷ $', 'billion USD')
        .replaceAll('%/năm', '%/year')
        .replaceAll('USD/lít', 'USD/litre')
        .replaceAll('chỉ số', 'index');
}

function macroValue(value: number, sym: string, lang: 'vi' | 'en') {
    const formatted = TV_CONFIGS[sym].fmt(value);
    if (lang === 'vi') return formatted;
    return formatted
        .replaceAll('nghìn tỷ ₫', 'trillion VND')
        .replaceAll('triệu ₫', 'million VND')
        .replaceAll('tỷ $', 'billion USD')
        .replaceAll('M người', 'million people');
}

function loadMacroHistoryBatch(symbols: string[]): Promise<Record<string, PricePoint[]>> {
    if (!symbols.length) return Promise.resolve({});
    const days = Math.max(...symbols.map((symbol) => TV_CONFIGS[symbol].defaultDays));
    return apiFetch(API.MACRO_HISTORY_BATCH(symbols, days))
        .then((response) => response.ok ? response.json() : {})
        .catch(() => ({} as Record<string, PricePoint[]>));
}

// ── Shared UI ─────────────────────────────────────────────────────────────────

function SkeletonCard() {
    return <div className="h-[100px] rounded-lg animate-pulse bg-slate-100 dark:bg-slate-800" />;
}
function SectionHeader({ title, subtitle }: { title: string; subtitle: string }) {
    return (
        <div className="mb-4">
            <h2 className="text-lg font-bold text-slate-900 dark:text-slate-100">{title}</h2>
            <p className="text-xs text-slate-500 dark:text-slate-400 mt-0.5">{subtitle}</p>
        </div>
    );
}

function MarketTableColumns() {
    return <colgroup><col className="w-[28%]" /><col className="w-[18%]" /><col className="hidden w-[18%] sm:table-column" /><col className="w-[18%]" /><col className="w-[18%]" /></colgroup>;
}

function MarketSnapshotTable({ items, snapshots, showFlags = true }: { items: readonly FFCardDef[]; snapshots: Map<string, FFPrice>; showFlags?: boolean }) {
    const { lang } = useLanguage();
    const common = translations[lang].common;
    const marketFlag = (channel: string) => channel.startsWith('Nikkei') ? '🇯🇵' : channel.startsWith('KOSPI') ? '🇰🇷' : channel.startsWith('ASX') ? '🇦🇺' : channel.startsWith('DAX') ? '🇩🇪' : channel.startsWith('FTSE') ? '🇬🇧' : channel.startsWith('CAC') || channel.startsWith('STOXX') ? '🇪🇺' : '🇺🇸';
    return (
        <div className="overflow-x-auto border-y border-slate-200 bg-white dark:border-slate-800 dark:bg-slate-900">
            <table className="w-full table-fixed text-left text-sm">
                <MarketTableColumns />
                <thead className="border-b border-slate-200 text-sm font-semibold text-slate-700 dark:border-slate-800 dark:text-slate-300">
                    <tr><th className="px-3 py-3 md:px-4">{common.name}</th><th className="px-3 py-3 text-right md:px-4">{common.latest}</th><th className="hidden px-3 py-3 text-right sm:table-cell md:px-4">{common.open}</th><th className="px-3 py-3 text-right md:px-4">{common.change}</th><th className="px-3 py-3 text-right md:px-4">{common.changePercent}</th></tr>
                </thead>
                <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                    {items.map((item) => {
                        const snap = snapshots.get(item.channel);
                        const change = snap ? snap.price - snap.dayOpen : null;
                        const up = (snap?.changePercent ?? 0) >= 0;
                        return <tr key={item.channel} className="transition-colors hover:bg-slate-50 dark:hover:bg-slate-800/60"><td className="px-3 py-3.5 font-semibold text-slate-900 md:px-4 dark:text-slate-100">{showFlags && <span className="mr-3">{marketFlag(item.channel)}</span>}{item.label}</td><td className="px-3 py-3.5 text-right font-medium tabular-nums md:px-4">{snap ? item.fmt(snap.price) : <span className="inline-block h-4 w-16 animate-pulse rounded bg-slate-100 dark:bg-slate-800" />}</td><td className="hidden px-3 py-3.5 text-right tabular-nums sm:table-cell md:px-4">{snap ? item.fmt(snap.dayOpen) : '—'}</td><td className={`px-3 py-3.5 text-right font-semibold tabular-nums md:px-4 ${up ? 'text-emerald-600' : 'text-rose-600'}`}>{change === null ? '—' : `${change >= 0 ? '+' : ''}${item.fmt(change)}`}</td><td className={`px-3 py-3.5 text-right font-semibold tabular-nums md:px-4 ${up ? 'text-emerald-600' : 'text-rose-600'}`}>{snap ? `${snap.changePercent >= 0 ? '+' : ''}${snap.changePercent.toFixed(2)}%` : '—'}</td></tr>;
                    })}
                </tbody>
            </table>
        </div>
    );
}

function CardGrid({ items, isVnd }: { items: RateItem[]; isVnd: boolean }) {
    const { lang } = useLanguage();
    const common = translations[lang].common;
    const [selected, setSelected] = useState<string | null>(null);
    const selectedItem = items.find((i) => i.symbol === selected) ?? null;
    const openHistory = (sym: string) => setSelected(sym);
    return (
        <div>
            <div className="overflow-x-auto border-y border-slate-200 bg-white dark:border-slate-800 dark:bg-slate-900">
                <table className="w-full table-fixed text-left text-sm">
                    <MarketTableColumns />
                    <thead className="border-b border-slate-200 text-sm font-semibold text-slate-700 dark:border-slate-800 dark:text-slate-300">
                        <tr>
                            <th className="px-3 py-3 md:px-4">{common.name}</th>
                            <th className="px-3 py-3 text-right md:px-4">{common.latest}</th>
                            <th className="hidden px-3 py-3 text-right sm:table-cell md:px-4">{common.open}</th>
                            <th className="px-3 py-3 text-right md:px-4">{common.change}</th>
                            <th className="px-3 py-3 text-right md:px-4">{common.changePercent}</th>
                        </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                        {items.map((item) => {
                            const up = item.changePercent >= 0;
                            const tone = up ? 'text-emerald-600 dark:text-emerald-400' : 'text-rose-600 dark:text-rose-400';
                            const format = isVnd ? fmtVndPrice : fmtUsdPrice;
                            return <tr key={item.symbol} onClick={event => {
                                event.currentTarget.querySelector('button')?.focus({ preventScroll: true });
                                openHistory(item.symbol);
                            }} className="cursor-pointer transition-colors hover:bg-blue-50/60 dark:hover:bg-blue-950/20">
                                <td className="px-3 py-3.5 md:px-4"><button type="button" aria-haspopup="dialog" aria-label={`${item.name}: ${localizedCopy[lang].app_lang_macro_page.viewChartAndDownloadData}`} className="text-left font-semibold text-slate-900 dark:text-slate-100">{item.name}</button>{!isVnd && item.unit && <p className="mt-0.5 text-xs text-slate-500">{item.unit}</p>}</td>
                                <td className="px-3 py-3.5 text-right font-medium tabular-nums md:px-4">{format(item.price)}{!isVnd && item.updatedAt && <p className="mt-0.5 whitespace-nowrap text-xs font-normal text-slate-400">{macroDate(item.updatedAt, lang)}</p>}</td>
                                <td className="hidden px-3 py-3.5 text-right tabular-nums sm:table-cell md:px-4">{format(item.price - item.change)}</td>
                                <td className={`px-3 py-3.5 text-right font-semibold tabular-nums md:px-4 ${tone}`}>{isVnd ? fmtVndChange(item.change) : fmtUsdChange(item.change)}</td>
                                <td className={`px-3 py-3.5 text-right font-semibold tabular-nums md:px-4 ${tone}`}>{item.changePercent >= 0 ? '+' : ''}{item.changePercent.toFixed(2)}%</td>

                            </tr>;
                        })}
                    </tbody>
                </table>
            </div>
            {selectedItem && <MacroHistoryModal key={selectedItem.symbol} series={{
                symbol: selectedItem.symbol, title: selectedItem.name,
                unit: selectedItem.unit ?? (isVnd ? 'VND' : 'USD'), source: 'Yahoo Finance',
                formatValue: isVnd ? fmtVndPrice : fmtUsdPrice, defaultDays: 365,
            }} onClose={() => setSelected(null)} />}

        </div>
    );
}

function getDeltaDirection(delta: number | null) {
    if (delta === null) return 'flat';
    if (delta > 0) return 'up';
    if (delta < 0) return 'down';
    return 'flat';
}

function formatComparisonText(delta: number | null, label: string, unitLabel: string, formatter: (v: number) => string, lang: 'vi' | 'en') {
    const copy = translations[lang].macro;
    if (delta === null) return copy.insufficient;
    const abs = Math.abs(delta);
    if (unitLabel.includes('%')) return `${delta >= 0 ? '+' : '-'}${abs.toFixed(2)} ${copy.percentagePointsVs} ${label}`;
    return `${delta >= 0 ? '+' : '-'}${formatter(abs)} ${copy.versus} ${label}`;
}

function buildTvSummary(sym: string, points: PricePoint[], lang: 'vi' | 'en') {
    const cfg = TV_CONFIGS[sym];
    const copy = translations[lang].macro;
    const latest = points.at(-1)?.close ?? null;
    const compareLag = cfg.compareLag ?? (cfg.freq === 'annual' ? 1 : cfg.freq === 'daily' ? 1 : 12);
    const comparePoint = points.length > compareLag ? points.at(-(compareLag + 1))?.close ?? null : null;
    const delta = latest !== null && comparePoint !== null ? latest - comparePoint : null;
    return {
        latest,
        updatedAt: points.at(-1)?.date ?? null,
        delta,
        comparisonText: formatComparisonText(delta, cfg.compareLabel ?? copy.previousPeriod, cfg.unitLabel, (value) => macroValue(value, sym, lang), lang),
        comparisonLabel: cfg.compareLabel === 'cùng kỳ' ? copy.samePeriod : cfg.compareLabel === 'năm trước' ? copy.previousYear : copy.previousPeriod,
    };
}

function splitMacroValue(text: string) {
    const match = text.match(/^([+-]?\$?[\d.,]+%?)(.*)$/);
    return match ? { value: match[1], suffix: match[2].trim() } : { value: text, suffix: '' };
}

function Sparkline({ points, tone }: { points: PricePoint[]; tone: 'up' | 'down' | 'flat' }) {
    const values = points.slice(-SPARKLINE_POINTS).map(point => point.close).filter(Number.isFinite);
    if (values.length < 2) return null;
    const width = 112;
    const height = 40;
    const min = Math.min(...values);
    const max = Math.max(...values);
    const range = max - min || 1;
    const coords = values.map((value, index) => [
        (index / (values.length - 1)) * width,
        min === max ? height / 2 : height - 3 - ((value - min) / range) * (height - 6),
    ]);
    const line = coords.map(([x, y]) => `${x.toFixed(1)},${y.toFixed(1)}`).join(' ');
    const lineColor = tone === "up" ? "text-emerald-600 dark:text-emerald-400" : tone === "down" ? "text-rose-600 dark:text-rose-400" : "text-slate-500 dark:text-slate-400";
    const [lastX, lastY] = coords[coords.length - 1];
    return (
        <svg viewBox={`0 0 ${width} ${height}`} width={width} height={height} className={`shrink-0 overflow-visible ${lineColor}`} aria-hidden="true">
            <polygon points={`0,${height} ${line} ${width},${height}`} fill="currentColor" opacity={0.08} />
            <polyline points={line} fill="none" stroke="currentColor" strokeWidth={1.75} strokeLinejoin="round" strokeLinecap="round" />
            <circle cx={lastX} cy={lastY} r={2.75} fill="currentColor" />
        </svg>
    );
}

function VietnamIndicatorSkeleton() {
    return (
        <div className="rounded-xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900">
            <div className="h-4 w-2/3 animate-pulse rounded bg-slate-100 dark:bg-slate-800" />
            <div className="mt-2 h-3 w-1/3 animate-pulse rounded bg-slate-100 dark:bg-slate-800" />
            <div className="mt-6 h-8 w-1/2 animate-pulse rounded bg-slate-100 dark:bg-slate-800" />
            <div className="mt-4 h-3 w-1/4 animate-pulse rounded bg-slate-100 dark:bg-slate-800" />
        </div>
    );
}

function VietnamIndicatorCard({ sym, points, onOpen }: { sym: string; points: PricePoint[] | null; onOpen: () => void }) {
    const { lang } = useLanguage();
    const copy = translations[lang].macro;
    const cfg = TV_CONFIGS[sym];
    const label = macroLabel(sym, cfg.titleVN, lang);
    if (!points) return <VietnamIndicatorSkeleton />;
    const summary = buildTvSummary(sym, points, lang);
    const tone = getDeltaDirection(summary.delta);
    const chipClass = tone === 'up'
        ? 'bg-emerald-50 text-emerald-700 dark:bg-emerald-950/40 dark:text-emerald-400'
        : tone === 'down'
            ? 'bg-rose-50 text-rose-700 dark:bg-rose-950/40 dark:text-rose-400'
            : 'bg-slate-100 text-slate-600 dark:bg-slate-800 dark:text-slate-300';
    const latest = summary.latest === null ? null : splitMacroValue(macroValue(summary.latest, sym, lang));
    const deltaText = summary.delta === null ? null : `${summary.delta >= 0 ? '+' : '-'}${macroValue(Math.abs(summary.delta), sym, lang)}`;
    return (
        <button
            type="button"
            onClick={onOpen}
            aria-haspopup="dialog"
            aria-label={`${label}: ${localizedCopy[lang].app_lang_macro_page.viewChartAndDownloadData}`}
            className="group flex h-full flex-col rounded-xl border border-slate-200 bg-white p-4 text-left shadow-sm outline-none transition hover:-translate-y-0.5 hover:border-blue-300 hover:shadow-md focus-visible:ring-2 focus-visible:ring-blue-500 dark:border-slate-800 dark:bg-slate-900 dark:hover:border-blue-700"
        >
            <div className="flex w-full items-start justify-between gap-3">
                <div className="min-w-0">
                    <p className="text-sm font-semibold leading-snug text-slate-900 transition-colors group-hover:text-blue-700 dark:text-slate-100 dark:group-hover:text-blue-400">{label}</p>
                    <p className="mt-0.5 truncate text-xs text-slate-500 dark:text-slate-400">{macroUnit(cfg.unitLabel, lang)} · {cfg.source.split(' · ')[0]}</p>
                </div>
                <span aria-hidden="true" className="shrink-0 text-sm text-slate-300 transition-colors group-hover:text-blue-600 dark:text-slate-600 dark:group-hover:text-blue-400">↗</span>
            </div>
            <div className="mt-5 flex w-full flex-wrap items-end justify-between gap-3">
                <div className="min-w-0">
                    <p className="flex flex-wrap items-baseline gap-x-1.5 text-slate-900 dark:text-slate-50">
                        <span className="text-2xl font-bold tabular-nums tracking-tight">{latest?.value ?? '—'}</span>
                        {latest?.suffix && <span className="text-xs font-medium text-slate-500 dark:text-slate-400">{latest.suffix}</span>}
                    </p>
                    <div className="mt-2 flex flex-wrap items-center gap-x-2 gap-y-1" title={summary.comparisonText}>
                        <span className={`rounded-md px-1.5 py-0.5 text-xs font-semibold tabular-nums ${chipClass}`}>{deltaText ?? '—'}</span>
                        <span className="text-xs text-slate-500 dark:text-slate-400">{deltaText ? `${copy.versus} ${summary.comparisonLabel}` : copy.insufficient}</span>
                    </div>
                </div>
                <Sparkline points={points} tone={tone} />
            </div>
            <div className="mt-auto w-full pt-4">
                <p className="border-t border-slate-100 pt-2.5 text-xs text-slate-500 dark:border-slate-800 dark:text-slate-400">
                    {copy.date}: <span className="tabular-nums">{summary.updatedAt ? macroDate(summary.updatedAt, lang) : '—'}</span>
                </p>
            </div>
        </button>
    );
}

function formatMacroAxisValue(value: number, sym: string) {
    const unit = TV_CONFIGS[sym].unitLabel;
    if (unit.includes('%')) return `${(Math.abs(value) < 0.05 ? 0 : value).toFixed(1)}%`;
    if (unit.includes('nghìn tỷ')) return (value / 1e12).toLocaleString('en-US', { maximumFractionDigits: 0 });
    if (unit.includes('tỷ $')) return (value / 1e9).toLocaleString('en-US', { maximumFractionDigits: 1 });
    if (unit.includes('triệu ₫')) return (value / 1e6).toLocaleString('en-US', { maximumFractionDigits: 1 });
    if (unit.includes('triệu người')) return (value / 1e6).toLocaleString('en-US', { maximumFractionDigits: 1 });
    if (unit === 'USD') return `$${value.toLocaleString('en-US', { maximumFractionDigits: 0 })}`;
    if (unit.includes('USD/lít')) return `$${value.toFixed(2)}`;
    return value.toLocaleString('en-US', { maximumFractionDigits: 2 });
}

function macroValueScale(sym: string) {
    const unit = TV_CONFIGS[sym].unitLabel;
    if (unit.includes('nghìn tỷ')) return 1e12;
    if (unit.includes('tỷ $')) return 1e9;
    if (unit.includes('triệu')) return 1e6;
    return 1;
}

function VietnamMacroTab() {
    const { lang } = useLanguage();
    const copy = translations[lang].macro;
    const [activeSubTab, setActiveSubTab] = useState<VietnamSubTabId>('growth');
    const [selected, setSelected] = useState<string | null>(null);
    const [history, setHistory] = useState<{ tab: VietnamSubTabId; data: Record<string, PricePoint[]> } | null>(null);
    const activeSymbols = VIETNAM_TAB_TV[activeSubTab];

    useEffect(() => {
        let active = true;
        loadMacroHistoryBatch(VIETNAM_TAB_TV[activeSubTab]).then((data) => {
            if (active) setHistory({ tab: activeSubTab, data });
        });
        return () => { active = false; };
    }, [activeSubTab]);

    return (
        <div className="space-y-5">
            <section>
                <SectionHeader title={copy.vietnamIndicators} subtitle={copy.subtitles[activeSubTab]} />
                <div className="flex flex-wrap gap-2">
                    {VIETNAM_SUBTABS.map((tab) => (
                        <button
                            key={tab.id}
                            onClick={() => {
                                setActiveSubTab(tab.id);
                            }}
                            className={`rounded-full border px-4 py-2 text-sm font-semibold transition-colors ${
                                activeSubTab === tab.id
                                    ? 'border-blue-600 bg-blue-50 text-blue-700 dark:bg-blue-950/30 dark:text-blue-300'
                                    : 'border-slate-200 bg-white text-slate-600 dark:border-slate-800 dark:bg-slate-900 dark:text-slate-300 hover:border-blue-300 dark:hover:border-blue-700'
                            }`}
                        >
                            {copy.tabs[tab.id]}
                        </button>
                    ))}
                </div>

                <p className="mt-4 text-xs text-slate-500 dark:text-slate-400">{localizedCopy[lang].app_lang_macro_page.selectAnIndicatorToViewIts}</p>
                <div className="mt-3 grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3 2xl:grid-cols-4">
                    {activeSymbols.map(sym => <VietnamIndicatorCard key={sym} sym={sym} onOpen={() => setSelected(sym)} points={history?.tab === activeSubTab ? history.data[sym] ?? [] : null} />)}
                </div>


            </section>
            {selected && <MacroHistoryModal key={selected} series={vietnamSeries(selected, lang)} onClose={() => setSelected(null)} />}
        </div>
    );
}

function vietnamSeries(sym: string, lang: 'vi' | 'en'): MacroSeries {
    const cfg = TV_CONFIGS[sym];
    return {
        symbol: sym, title: macroLabel(sym, cfg.titleVN, lang), unit: macroUnit(cfg.unitLabel, lang),
        source: cfg.source.split(' · ')[0], formatValue: value => macroValue(value, sym, lang),
        formatAxis: value => formatMacroAxisValue(value, sym), valueScale: macroValueScale(sym),
        defaultDays: 1825,
    };
}

// ── World Tab — isolated component so WS subs don't affect Vietnam tab ────────

function WorldTab() {
    const { lang } = useLanguage();
    const copy = translations[lang].macro.global;
    const [view, setView]           = useState<'indices' | 'fx' | 'commodities'>('indices');
    const [region, setRegion]       = useState<'asia' | 'europe' | 'americas'>('asia');
    const [rates, setRates]         = useState<RatesData | null>(null);
    const [ratesLoading, setRL]     = useState(true);
    const [ffForex, setFfForex]     = useState<Map<string, FFPrice>>(new Map());
    const [ffIndices, setFfIndices] = useState<Map<string, FFPrice>>(new Map());

    const loadRates = useCallback(() => {
        void apiFetch(API.MACRO_RATES, { cache: 'no-store' })
            .then(r => r.ok ? r.json() : null)
            .then(data => { if (data) setRates(data); })
            .catch(() => { /* Retain the last available rates. */ })
            .finally(() => setRL(false));
    }, []);

    useEffect(() => {
        if (view === 'indices') return;
        loadRates();
        const initialRefresh = setTimeout(loadRates, 2000);
        const t = setInterval(loadRates, RATES_REFRESH_MS);

        return () => { clearTimeout(initialRefresh); clearInterval(t); };
    }, [loadRates, view]);

    useEffect(() => {
        const ws = getFFWS();
        const forexUnsubs   = FF_FOREX_CHANNELS.map(def =>
            ws.subscribe(def.channel, (snap: FFPrice) => setFfForex(prev => new Map(prev).set(def.channel, snap)))
        );
        const indicesUnsubs = FF_ALL_INDEX_CHANNELS.map(def =>
            ws.subscribe(def.channel, (snap: FFPrice) => setFfIndices(prev => new Map(prev).set(def.channel, snap)))
        );

        return () => {
            [...forexUnsubs, ...indicesUnsubs].forEach(fn => fn());
        };
    }, []);

    const fxRates     = rates?.exchange_rates ?? [];
    const commodities = rates?.commodities    ?? [];
    const regionItems = region === 'asia' ? FF_ASIA_CHANNELS : region === 'europe' ? FF_EUROPE_CHANNELS : FF_AMERICAS_CHANNELS;
    const regionalCopy = region === 'asia'
        ? { title: copy.asia, hours: 'Tokyo 7:00–13:30 · Sydney 7:00–13:00' }
        : region === 'europe'
            ? { title: copy.europe, hours: 'Frankfurt/London 14:00–22:30' }
            : { title: copy.americas, hours: 'NYSE/NASDAQ 20:30–03:00' };

    return (
        <div className="space-y-6">
            <div className="border-b border-slate-200 dark:border-slate-800">
                <div className="flex gap-1 overflow-x-auto" role="tablist" aria-label={copy.aria}>
                    {([['indices', copy.indices], ['fx', copy.currencies], ['commodities', copy.commodities]] as const).map(([id, label]) => <button key={id} type="button" role="tab" aria-selected={view === id} onClick={() => setView(id)} className={`shrink-0 border-b-2 px-4 py-3 text-sm font-semibold ${view === id ? 'border-blue-600 text-blue-700 dark:text-blue-400' : 'border-transparent text-slate-500 hover:text-slate-900 dark:hover:text-slate-100'}`}>{label}</button>)}
                </div>
            </div>

            {view === 'indices' && <section>
                <SectionHeader title={regionalCopy.title} subtitle={`${regionalCopy.hours} · ${copy.vietnamTime}`} />
                <div className="mb-4 flex flex-wrap gap-2">{([['asia', copy.asia], ['europe', copy.europe], ['americas', copy.americas]] as const).map(([id, label]) => <button key={id} type="button" onClick={() => setRegion(id)} className={`rounded-full border px-4 py-2 text-sm font-semibold ${region === id ? 'border-blue-600 bg-blue-50 text-blue-700 dark:bg-blue-950/30 dark:text-blue-300' : 'border-slate-200 text-slate-600 dark:border-slate-800 dark:text-slate-300'}`}>{label}</button>)}</div>
                <MarketSnapshotTable items={regionItems} snapshots={ffIndices} />
            </section>}

            {/* VND Exchange Rates */}
            {view === 'fx' && <><section>
                <SectionHeader title={copy.vndRates} subtitle={copy.vndRatesSubtitle} />
                {ratesLoading
                    ? <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">{Array.from({ length: 4 }).map((_, i) => <SkeletonCard key={i} />)}</div>
                    : fxRates.length === 0
                    ? <p className="text-sm text-slate-500 py-6">{copy.ratesUnavailable}</p>
                    : <CardGrid items={fxRates} isVnd={true} />}
            </section>

            {/* Forex */}
            <section>
                <SectionHeader title={copy.globalFx} subtitle={copy.globalFxSubtitle} />
                <div className="space-y-4">
                    <TradingViewForexTable />
                    <MarketSnapshotTable items={FF_FOREX_CHANNELS} snapshots={ffForex} showFlags={false} />
                </div>
            </section></>}

            {/* Commodities */}
            {view === 'commodities' && <section>
                <SectionHeader title={copy.globalCommodities} subtitle={copy.commoditiesSubtitle} />
                {ratesLoading
                    ? <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">{Array.from({ length: 4 }).map((_, i) => <SkeletonCard key={i} />)}</div>
                    : commodities.length === 0
                    ? <p className="text-sm text-slate-500 py-6">{copy.commoditiesUnavailable}</p>
                    : <CardGrid items={commodities} isVnd={false} />}
            </section>}
        </div>
    );
}

// ── Page ──────────────────────────────────────────────────────────────────────

type TabId = 'vietnam' | 'world';

export default function MacroPage() {
    const { lang } = useLanguage();
    const copy = translations[lang].macro;
    const [activeTab, setActiveTab] = useState<TabId>('vietnam');
    const tabs: Array<{ id: TabId; label: string }> = [{ id: 'vietnam', label: copy.vietnam }, { id: 'world', label: copy.world }];

    return (
        <div className="min-h-screen bg-slate-50 text-slate-900 dark:bg-slate-950 dark:text-slate-100">
            <div className="mx-auto max-w-[1600px] space-y-4 p-4 md:p-6">
                <header className="mb-5">
                    <h1 className="text-3xl font-bold leading-tight tracking-tight text-slate-900 dark:text-slate-100 md:text-4xl">
                        {copy.pageTitle} <span className="text-blue-600 dark:text-blue-400">{copy.pageAccent}</span>
                    </h1>
                    <div className="mt-2 h-1 w-32 rounded bg-blue-500" />
                    <p className="mt-3 max-w-4xl text-sm text-slate-600 dark:text-slate-300 md:text-base">{copy.pageSubtitle}</p>
                    <div className="mt-5 flex overflow-x-auto border-b border-slate-200 dark:border-slate-800">
                        {tabs.map(tab => (
                            <button key={tab.id} onClick={() => setActiveTab(tab.id)}
                                className={`shrink-0 border-b-2 px-5 py-3 text-base font-semibold transition-colors
                                    ${activeTab === tab.id
                                        ? 'border-blue-600 text-blue-700 dark:text-blue-400'
                                        : 'border-transparent text-slate-600 hover:text-slate-900 dark:text-slate-400 dark:hover:text-slate-100'}`}>
                                {tab.label}
                            </button>
                        ))}
                    </div>
                </header>

                {/* ── Vietnam Tab ── */}
                {activeTab === 'vietnam' && <VietnamMacroTab />}

                {/* ── World Tab ── */}
                {activeTab === 'world' && <WorldTab />}

            </div>
        </div>
    );
}
