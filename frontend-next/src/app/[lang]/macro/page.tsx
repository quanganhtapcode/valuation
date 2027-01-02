'use client';


import PageHeader from '@/components/layout/PageHeader';
import PageTabs from '@/components/ui/PageTabs';
import { DataTable, TableTitle } from '@/components/ui/DataTable';
import { localizedCopy } from '@/lib/i18n/copy';
import { apiFetch } from '@/lib/api/fetch';

import { useCallback, useEffect, useState } from 'react';
import dynamic from 'next/dynamic';
import { API } from '@/lib/api';
import { macroDate } from '@/components/Macro/macroData';
import { getFFWS, FFPrice } from '@/lib/market/ffWS';
import { useLanguage } from '@/contexts/LanguageContext';
import type { Lang } from '@/lib/i18n/translations';
import { translations } from '@/lib/i18n/translations';
import TradingViewForexTable from '@/components/Macro/TradingViewForexTable';
import SegmentedControl from '@/components/ui/SegmentedControl';
import {
    FF_ALL_INDEX_CHANNELS,
    FF_AMERICAS_CHANNELS,
    FF_ASIA_CHANNELS,
    FF_EUROPE_CHANNELS,
    FF_FOREX_CHANNELS,
    RATES_REFRESH_MS,
    fmtUsdChange,
    fmtUsdPrice,
    fmtVndChange,
    fmtVndPrice,
    type FFCardDef,
    type RateItem,
    type RatesData,
} from './config';


const MacroHistoryModal = dynamic(() => import('@/components/Macro/MacroHistoryModal'), { ssr: false });

const COMMODITIES_CN: Record<string, string> = { 'BZ=F': '布伦特原油', 'SI=F': '白银', 'ZR=F': '稻米', 'GC=F': '黄金' };

// The API writes "Vàng (Gold)".
function commodityName(item: RateItem, lang: Lang) {
    if (lang === 'vi') return item.name;
    return (lang === 'cn' && COMMODITIES_CN[item.symbol]) || /\(([^)]+)\)/.exec(item.name)?.[1] || item.name;
}

// ── Shared UI ─────────────────────────────────────────────────────────────────

function SkeletonCard() {
    return <div className="h-[100px] rounded-lg animate-pulse bg-slate-100 dark:bg-slate-800" />;
}
function SectionHeader({ title, subtitle }: { title: string; subtitle: string }) {
    return (
        <div className="mb-2 sm:mb-4">
            <TableTitle as="h2">{title}</TableTitle>
            <p className="mt-0.5 hidden text-xs text-slate-500 sm:block dark:text-slate-400">{subtitle}</p>
        </div>
    );
}

type SnapshotGroup = { title?: string; note?: string; items: readonly FFCardDef[] };

function MarketSnapshotTable({ groups, snapshots }: { groups: SnapshotGroup[]; snapshots: Map<string, FFPrice> }) {
    const { lang } = useLanguage();
    const common = translations[lang].common;
    return (
        <div className="overflow-x-auto border-y border-slate-200 bg-white dark:border-slate-800 dark:bg-slate-900">
            <DataTable variant="compact" className="table-auto text-left sm:table-fixed">
                
                <thead>
                    <tr><th className="sm:w-[28%]">{common.name}</th><th className="w-px whitespace-nowrap text-right sm:w-[18%]">{common.latest}</th><th className="hidden text-right sm:table-cell sm:w-[18%]">{common.open}</th><th className="hidden text-right sm:table-cell sm:w-[18%]">{common.change}</th><th className="w-px whitespace-nowrap text-right sm:w-[18%]">{common.changePercent}</th></tr>
                </thead>
                {groups.map((group, index) => (
                    <tbody key={group.title ?? index} className="divide-y divide-slate-100 dark:divide-slate-800">
                        {group.title && <tr className="bg-slate-50/80 dark:bg-slate-800/40">
                            <th colSpan={5} scope="rowgroup" className="px-3 py-1.5 text-xs font-semibold text-slate-500 md:px-4 dark:text-slate-400">
                                {group.title}{group.note && <span className="ml-2 hidden font-normal text-slate-400 sm:inline dark:text-slate-500">{group.note}</span>}
                            </th>
                        </tr>}
                        {group.items.map((item) => {
                            const snap = snapshots.get(item.channel);
                            const change = snap ? snap.price - snap.dayOpen : null;
                            const up = (snap?.changePercent ?? 0) >= 0;
                            const tone = up ? 'text-emerald-600 dark:text-emerald-400' : 'text-rose-600 dark:text-rose-400';
                            return <tr key={item.channel} className="transition-colors">
                                <td className="font-medium text-slate-900 dark:text-slate-100">{item.label}</td>
                                <td className="text-right">{snap ? item.fmt(snap.price) : <span className="inline-block h-4 w-16 animate-pulse rounded bg-slate-100 dark:bg-slate-800" />}</td>
                                <td className="hidden text-right text-slate-500 sm:table-cell">{snap ? item.fmt(snap.dayOpen) : '—'}</td>
                                <td className={`hidden text-right font-medium sm:table-cell ${tone}`}>{change === null ? '—' : `${change >= 0 ? '+' : ''}${item.fmt(change)}`}</td>
                                <td className={`text-right font-medium ${tone}`}>{snap ? `${snap.changePercent >= 0 ? '+' : ''}${snap.changePercent.toFixed(2)}%` : '—'}</td>
                            </tr>;
                        })}
                    </tbody>
                ))}
            </DataTable>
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
                <DataTable variant="compact" className="table-auto text-left sm:table-fixed">
                    
                    <thead>
                        <tr>
                            <th className="sm:w-[28%]">{common.name}</th>
                            <th className="w-px whitespace-nowrap text-right sm:w-[18%]">{common.latest}</th>
                            <th className="hidden text-right sm:table-cell sm:w-[18%]">{common.open}</th>
                            <th className="hidden text-right sm:table-cell sm:w-[18%]">{common.change}</th>
                            <th className="w-px whitespace-nowrap text-right sm:w-[18%]">{common.changePercent}</th>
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
                            }} className="cursor-pointer transition-colors hover:bg-cyan-50/60 dark:hover:bg-cyan-950/20">
                                <td><button type="button" aria-haspopup="dialog" aria-label={`${item.name}: ${localizedCopy[lang].app_lang_macro_page.viewChartAndDownloadData}`} className="text-left font-medium text-slate-900 dark:text-slate-100">{item.name}</button>{!isVnd && item.unit && <p className="mt-0.5 text-xs text-slate-500">{item.unit}</p>}</td>
                                <td className="text-right">{format(item.price)}{!isVnd && item.updatedAt && <p className="mt-0.5 whitespace-nowrap text-xs font-normal text-slate-400">{macroDate(item.updatedAt, lang)}</p>}</td>
                                <td className="hidden text-right sm:table-cell">{format(item.price - item.change)}</td>
                                <td className={`hidden text-right font-medium sm:table-cell ${tone}`}>{isVnd ? fmtVndChange(item.change) : fmtUsdChange(item.change)}</td>
                                <td className={`text-right font-medium ${tone}`}>{item.changePercent >= 0 ? '+' : ''}{item.changePercent.toFixed(2)}%</td>

                            </tr>;
                        })}
                    </tbody>
                </DataTable>
            </div>
            {selectedItem && <MacroHistoryModal key={selectedItem.symbol} series={{
                symbol: selectedItem.symbol, title: selectedItem.name,
                unit: selectedItem.unit ?? (isVnd ? 'VND' : 'USD'), source: 'Yahoo Finance',
                formatValue: isVnd ? fmtVndPrice : fmtUsdPrice, defaultDays: 365,
            }} onClose={() => setSelected(null)} />}

        </div>
    );
}

const VietnamMacroTab = dynamic(() => import('@/components/Macro/VietnamReport'));

// ── World Tab — isolated component so WS subs don't affect Vietnam tab ────────

function WorldTab() {
    const { lang } = useLanguage();
    const copy = translations[lang].macro.global;
    const [view, setView]           = useState<'indices' | 'fx' | 'commodities'>('indices');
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
    const commodities = (rates?.commodities ?? []).map(item => ({ ...item, name: commodityName(item, lang) }));
    const indexGroups: SnapshotGroup[] = [
        { title: copy.asia, note: `Tokyo 7:00–13:30 · Sydney 7:00–13:00 · ${copy.vietnamTime}`, items: FF_ASIA_CHANNELS },
        { title: copy.europe, note: `Frankfurt/London 14:00–22:30 · ${copy.vietnamTime}`, items: FF_EUROPE_CHANNELS },
        { title: copy.americas, note: `NYSE/NASDAQ 20:30–03:00 · ${copy.vietnamTime}`, items: FF_AMERICAS_CHANNELS },
    ];

    return (
        <div className="space-y-4 sm:space-y-6">
            <SegmentedControl
                ariaLabel={copy.aria}
                value={view}
                onChange={setView}
                options={[{ id: 'indices', label: copy.indices }, { id: 'fx', label: copy.currencies }, { id: 'commodities', label: copy.commodities }]}
            />

            {view === 'indices' && <MarketSnapshotTable groups={indexGroups} snapshots={ffIndices} />}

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
                    <div className="hidden md:block"><TradingViewForexTable /></div>
                    <MarketSnapshotTable groups={[{ items: FF_FOREX_CHANNELS }]} snapshots={ffForex} />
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
        <div className="min-h-screen text-slate-900 dark:text-slate-100">
            <div className="page-shell space-y-4">
                <PageHeader title={copy.pageTitle} accent={copy.pageAccent} color="cyan" subtitle={copy.pageSubtitle}>
                    <PageTabs name="macro" color="cyan" ariaLabel={`${copy.pageTitle} ${copy.pageAccent}`} tabs={tabs} value={activeTab} onChange={setActiveTab} />
                </PageHeader>

                {/* ── Vietnam Tab ── */}
                {activeTab === 'vietnam' && <div role="tabpanel" id="macro-panel-vietnam" aria-labelledby="macro-tab-vietnam"><VietnamMacroTab /></div>}

                {/* ── World Tab ── */}
                {activeTab === 'world' && <div role="tabpanel" id="macro-panel-world" aria-labelledby="macro-tab-world"><WorldTab /></div>}

            </div>
        </div>
    );
}
