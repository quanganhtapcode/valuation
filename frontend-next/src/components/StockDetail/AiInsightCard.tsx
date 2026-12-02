'use client';

import { apiFetch } from '@/lib/apiFetch';

import { API } from '@/lib/apiCore';

import { useEffect, useState } from 'react';
import { useLanguage } from '@/contexts/LanguageContext';
import { translations } from '@/lib/translations';

// ── Types ────────────────────────────────────────────────────────────────

interface CombinedAnalysis {
    valuation_summary?: string;
    pe_assessment?: string;
    pb_assessment?: string;
    model_consensus?: string;
    target_price?: number | null;
    target_rationale?: string;
    recommendation?: string;
    upside_pct?: number | null;
    timing?: string;
    technical?: {
        trend?: string;
        support?: number | null;
        resistance?: number | null;
        signal?: string;
    };
    valuation_table?: {
        pe_ttm?: number | null;
        pe_2yr_avg?: number | null;
        pe_5yr_avg?: number | null;
        pe_sector?: number | null;
        pb_ttm?: number | null;
        pb_2yr_avg?: number | null;
        pb_5yr_avg?: number | null;
        pb_sector?: number | null;
    };
}

interface NewsThesis {
    overall_sentiment?: 'bullish' | 'mixed' | 'bearish';
    summary?: string;
    bull_case?: { point: string; news_ids?: (string | number)[] }[];
    bear_case?: { point: string; news_ids?: (string | number)[] }[];
    key_issues?: {
        title: string;
        bullish_view?: { text?: string; news_ids?: (string | number)[] };
        bearish_view?: { text?: string; news_ids?: (string | number)[] };
    }[];
    key_events?: string[];
    watch_out?: string;
}

interface AiInsightCardProps {
    symbol: string;
    analysisJson?: string | null;
    newsJson?: string | null;
    quarter?: string;
    model?: string;
    unavailable?: boolean;
}

interface LiveTechnicalSnapshot {
    asOf?: string;
    dailyPivot: boolean;
    rating?: string;
    price?: number | null;
    ema200?: number | null;
    support?: number | null;
    resistance?: number | null;
}

function KeyIssues({ issues, lang }: { issues: NonNullable<NewsThesis['key_issues']>; lang: 'vi' | 'en' }) {
    const [openIndex, setOpenIndex] = useState(0);
    const copy = translations[lang].detail.aiInsight;

    return (
        <div className="space-y-2">
            <p className="text-xs font-semibold uppercase tracking-wider text-slate-400 dark:text-slate-500">{copy.keyIssues}</p>
            <div className="overflow-hidden rounded-xl border border-slate-200 dark:border-slate-700">
                {issues.map((issue, index) => {
                    const isOpen = index === openIndex;
                    const bull = issue.bullish_view;
                    const bear = issue.bearish_view;
                    const bullRefs = bull?.news_ids?.length || 0;
                    const bearRefs = bear?.news_ids?.length || 0;
                    return (
                        <div key={`${issue.title}-${index}`} className={index > 0 ? 'border-t border-slate-200 dark:border-slate-700' : ''}>
                            <button type="button" onClick={() => setOpenIndex(isOpen ? -1 : index)} className="flex w-full items-center justify-between gap-3 px-3 py-2.5 text-left text-sm font-medium text-slate-800 hover:bg-slate-50 dark:text-slate-100 dark:hover:bg-slate-800/50">
                                <span>{issue.title}</span>
                                <span className="text-slate-400">{isOpen ? '⌃' : '⌄'}</span>
                            </button>
                            {isOpen && (
                                <div className="grid grid-cols-1 divide-y divide-slate-200 bg-slate-50/60 sm:grid-cols-2 sm:divide-x sm:divide-y-0 dark:divide-slate-700 dark:bg-slate-900/40">
                                    <div className="p-3">
                                        <span className="inline-flex rounded-md bg-emerald-100 px-2 py-1 text-xs font-semibold text-emerald-700 dark:bg-emerald-900/40 dark:text-emerald-300">{copy.bullishView}</span>
                                        <p className="mt-2 text-sm leading-relaxed text-slate-700 dark:text-slate-300">{bull?.text || copy.noStrongNews}</p>
                                        {bullRefs > 0 && <span className="mt-3 inline-flex rounded-full border border-slate-200 bg-white px-2 py-1 text-xs text-slate-500 dark:border-slate-700 dark:bg-slate-800">◉ {copy.references(bullRefs)}</span>}
                                    </div>
                                    <div className="p-3">
                                        <span className="inline-flex rounded-md bg-rose-100 px-2 py-1 text-xs font-semibold text-rose-700 dark:bg-rose-900/40 dark:text-rose-300">{copy.bearishView}</span>
                                        <p className="mt-2 text-sm leading-relaxed text-slate-700 dark:text-slate-300">{bear?.text || copy.noStrongNews}</p>
                                        {bearRefs > 0 && <span className="mt-3 inline-flex rounded-full border border-slate-200 bg-white px-2 py-1 text-xs text-slate-500 dark:border-slate-700 dark:bg-slate-800">◉ {copy.references(bearRefs)}</span>}
                                    </div>
                                </div>
                            )}
                        </div>
                    );
                })}
            </div>
        </div>
    );
}

// ── Helpers ──────────────────────────────────────────────────────────────

function signalColor(s: string | undefined) {
    if (s === 'Tích cực' || s === 'Positive') return 'text-emerald-600 dark:text-emerald-400';
    if (s === 'Tiêu cực' || s === 'Negative') return 'text-rose-500 dark:text-rose-400';
    return 'text-gray-500 dark:text-gray-400';
}

function sentimentBadge(s: string | undefined, lang: 'vi' | 'en') {
    const copy = translations[lang].detail.aiInsight;
    if (s === 'bullish') return { label: copy.positive, cls: 'bg-emerald-100 text-emerald-700 dark:bg-emerald-900/40 dark:text-emerald-300' };
    if (s === 'bearish') return { label: copy.negative, cls: 'bg-rose-100 text-rose-700 dark:bg-rose-900/40 dark:text-rose-300' };
    return { label: copy.neutral, cls: 'bg-amber-100 text-amber-700 dark:bg-amber-900/40 dark:text-amber-300' };
}

function technicalSignal(rating: string | undefined, lang: 'vi' | 'en'): string {
    const copy = translations[lang].detail.aiInsight;
    const value = rating?.toUpperCase() || '';
    if (value.includes('VERY_GOOD') || value.includes('GOOD') || value.includes('BUY')) return copy.positive;
    if (value.includes('VERY_BAD') || value.includes('BAD') || value.includes('SELL')) return copy.negative;
    return copy.neutralTechnical;
}

function toLiveTechnicalSnapshot(payload: unknown): LiveTechnicalSnapshot | null {
    if (!payload || typeof payload !== 'object') return null;
    const response = payload as {
        success?: boolean;
        fetched_at_utc?: string;
        data?: {
            sessionDate?: string;
            source?: string;
            price?: number | null;
            gaugeSummary?: { rating?: string };
            movingAverages?: { name?: string; value?: number | null }[];
            pivot?: { support1?: number | null; resistance1?: number | null };
        };
    };
    if (!response.success || !response.data) return null;

    const ema200 = response.data.movingAverages?.find((item) => item.name?.toLowerCase() === 'ema200')?.value;
    return {
        asOf: response.data.sessionDate || response.fetched_at_utc?.slice(0, 10),
        dailyPivot: response.data.source === 'daily_ohlc',
        rating: response.data.gaugeSummary?.rating,
        price: response.data.price,
        ema200,
        support: response.data.pivot?.support1,
        resistance: response.data.pivot?.resistance1,
    };
}

function liveTrend(snapshot: LiveTechnicalSnapshot, lang: 'vi' | 'en'): string {
    const copy = translations[lang].detail.aiInsight;
    if (snapshot.price != null && snapshot.ema200 != null) {
        return snapshot.price < snapshot.ema200 ? copy.belowEma200 : copy.aboveEma200;
    }
    return copy.technicalSummary;
}

function formatTechnicalLevel(value: number, lang: 'vi' | 'en'): string {
    return Math.round(value).toLocaleString(translations[lang].overview.locale);
}

function LiveTechnicalSection({ snapshot, lang }: { snapshot: LiveTechnicalSnapshot; lang: 'vi' | 'en' }) {
    const signal = technicalSignal(snapshot.rating, lang);
    const copy = translations[lang].detail.aiInsight;

    return (
        <div className="space-y-1.5 px-4 py-3">
            <div className="flex items-center justify-between gap-3">
                <p className="text-xs font-semibold uppercase tracking-wider text-slate-400 dark:text-slate-500">{snapshot.dailyPivot ? translations[lang].detail.technical.pivotLevels : copy.technicalSignal}</p>
                {snapshot.asOf && <time className="text-xs text-slate-500" dateTime={snapshot.asOf}>{snapshot.asOf}</time>}
            </div>
            {snapshot.rating && <p className={`text-sm font-semibold ${signalColor(signal)}`}>{signal}</p>}
            <p className="text-sm leading-relaxed text-gray-600 dark:text-gray-400">{snapshot.dailyPivot ? copy.dailyPivotBasis : liveTrend(snapshot, lang)}</p>
            <div className="flex flex-wrap gap-x-3 gap-y-0.5 text-xs">
                {snapshot.support != null && (
                    <p className="text-gray-500 dark:text-gray-400">{copy.support}: <strong className="text-emerald-600 dark:text-emerald-400">{formatTechnicalLevel(snapshot.support, lang)}</strong></p>
                )}
                {snapshot.resistance != null && (
                    <p className="text-gray-500 dark:text-gray-400">{copy.resistance}: <strong className="text-rose-500 dark:text-rose-400">{formatTechnicalLevel(snapshot.resistance, lang)}</strong></p>
                )}
            </div>
        </div>
    );
}

// ── Component ────────────────────────────────────────────────────────────

export default function AiInsightCard({ symbol, analysisJson, newsJson, quarter, model, unavailable }: AiInsightCardProps) {
    const { lang } = useLanguage();
    const copy = translations[lang].detail.aiInsight;
    const [liveTechnical, setLiveTechnical] = useState<LiveTechnicalSnapshot | null>(null);

    useEffect(() => {
        if (!symbol) return;

        const controller = new AbortController();
        const loadTechnical = async () => {
            if (document.visibilityState !== 'visible' || controller.signal.aborted) return;
            try {
                const response = await apiFetch(API.STOCK_TECHNICAL(symbol), { signal: controller.signal });
                const next = response.ok ? toLiveTechnicalSnapshot(await response.json()) : null;
                if (!controller.signal.aborted) setLiveTechnical(next);
            } catch (error) {
                if ((error as Error).name !== 'AbortError') setLiveTechnical(null);
            }
        };

        void loadTechnical();
        const refreshId = window.setInterval(loadTechnical, 60_000);
        const refreshOnVisibility = () => {
            if (document.visibilityState === 'visible') void loadTechnical();
        };
        document.addEventListener('visibilitychange', refreshOnVisibility);
        return () => {
            controller.abort();
            window.clearInterval(refreshId);
            document.removeEventListener('visibilitychange', refreshOnVisibility);
        };
    }, [symbol]);

    let analysis: CombinedAnalysis | null = null;
    let news: NewsThesis | null = null;
    try { if (analysisJson) analysis = JSON.parse(analysisJson); } catch {}
    try { if (newsJson) news = JSON.parse(newsJson); } catch {}

    if (!analysis && !news) {
        return (
            <section className="flex h-full min-h-[260px] flex-col overflow-hidden rounded-xl border border-slate-200 bg-white dark:border-slate-700 dark:bg-slate-900" aria-labelledby="ai-insight-title">
                <div className="flex items-center justify-between border-b border-slate-100 px-4 py-3 dark:border-slate-800">
                    <span id="ai-insight-title" className="text-base font-semibold text-slate-800 dark:text-slate-100">{copy.title}</span>
                    <span className="rounded-full bg-slate-100 px-2 py-0.5 text-xs font-medium text-slate-500 dark:bg-slate-800 dark:text-slate-400">{unavailable ? copy.unavailable : copy.updating}</span>
                </div>
                {liveTechnical && <LiveTechnicalSection snapshot={liveTechnical} lang={lang} />}
                <div className="flex flex-1 flex-col items-center justify-center px-6 text-center">
                    <div className="flex h-10 w-10 items-center justify-center rounded-full bg-blue-50 text-lg dark:bg-blue-950/40">✦</div>
                    <h3 className="mt-3 text-sm font-semibold text-slate-700 dark:text-slate-200">{unavailable ? copy.noAnalysis : copy.preparing}</h3>
                    {!unavailable && <p className="mt-1 max-w-sm text-xs leading-relaxed text-slate-500 dark:text-slate-400">{copy.preparingDescription}</p>}
                </div>
                <p className="border-t border-slate-100 px-4 py-2 text-xs leading-relaxed text-slate-400 dark:border-slate-800 dark:text-slate-500">{copy.disclaimer}</p>
            </section>
        );
    }

    const hasIssues = (news?.key_issues?.length ?? 0) > 0;
    const hasBull = (news?.bull_case?.length ?? 0) > 0;
    const hasBear = (news?.bear_case?.length ?? 0) > 0;
    // A rule-based analysis deliberately stores an empty-news sentinel with only
    // a generic summary/watch-out. It is not a real news thesis and should not
    // be presented as one.
    const hasNews = hasIssues || hasBull || hasBear || (news?.key_events?.length ?? 0) > 0;
    const badge = sentimentBadge(news?.overall_sentiment, lang);

    return (
        <section className="flex h-full flex-col overflow-hidden rounded-xl border border-slate-200 bg-white dark:border-slate-700 dark:bg-slate-900" aria-labelledby="ai-insight-title">

            {/* ── Header ─────────────────────────────────────────────── */}
            <div className="flex items-center justify-between border-b border-slate-100 px-4 py-3 dark:border-slate-800">
                <div className="flex items-center gap-1.5">
                    <span id="ai-insight-title" className="text-base font-semibold text-slate-800 dark:text-slate-100">
                        {copy.title}
                    </span>
                    {model?.startsWith('rule-based') && <span className="text-xs text-slate-500">{copy.ruleBased}</span>}
                    {quarter && (
                        <span className="rounded-full bg-slate-100 px-2 py-0.5 text-xs font-medium text-slate-600 dark:bg-slate-800 dark:text-slate-300">
                            {quarter}
                        </span>
                    )}
                </div>
            </div>

            <div className="flex-1 divide-y divide-slate-100 dark:divide-slate-800">

                {/* Live snapshot from the same source as the Technical tab; never generated by AI. */}
                {liveTechnical && <LiveTechnicalSection snapshot={liveTechnical} lang={lang} />}

                {model?.startsWith('rule-based') && !hasNews && (
                    <p className="px-4 py-3 text-sm text-slate-500">{model === 'rule-based' ? copy.noNewsInput : copy.aiUnavailable}</p>
                )}
                {/* ── Zone 2: News Thesis ──────────────────────────────── */}
                {news && hasNews && (
                    <div className="px-4 py-3 space-y-2">
                        {/* Header */}
                        <div className="flex items-center gap-2">
                            <p className="text-xs font-semibold uppercase tracking-wider text-slate-400 dark:text-slate-500">{copy.newsThesis}</p>
                            <span className={`rounded-full px-2 py-0.5 text-xs font-semibold ${badge.cls}`}>
                                {badge.label}
                            </span>
                        </div>

                        {news.summary && (
                            <p className="text-sm leading-relaxed text-gray-600 dark:text-gray-400">
                                {news.summary}
                            </p>
                        )}

                        {hasIssues && news.key_issues && <KeyIssues issues={news.key_issues} lang={lang} />}

                        {/* Bull / Bear grid */}
                        {!hasIssues && (hasBull || hasBear) && (
                            <div className="grid grid-cols-2 gap-2">
                                {hasBull && (
                                    <div className="rounded-lg bg-emerald-50 dark:bg-emerald-950/20 border border-emerald-100 dark:border-emerald-900/30 p-2 space-y-1">
                                        <span className="rounded bg-emerald-100 px-1.5 py-0.5 text-[10px] font-bold text-emerald-700 dark:bg-emerald-900/50 dark:text-emerald-400">
                                            {copy.support}
                                        </span>
                                        {news.bull_case!.slice(0, 3).map((item, i) => (
                                            <div key={i} className="flex gap-1">
                                                <span className="text-emerald-500 text-[9px] mt-0.5 shrink-0">▸</span>
                                                <p className="text-xs leading-relaxed text-gray-700 dark:text-gray-300">
                                                    {item.point}
                                                </p>
                                            </div>
                                        ))}
                                    </div>
                                )}
                                {hasBear && (
                                    <div className="rounded-lg bg-rose-50 dark:bg-rose-950/20 border border-rose-100 dark:border-rose-900/30 p-2 space-y-1">
                                        <span className="rounded bg-rose-100 px-1.5 py-0.5 text-[10px] font-bold text-rose-700 dark:bg-rose-900/50 dark:text-rose-400">
                                            {copy.risks}
                                        </span>
                                        {news.bear_case!.slice(0, 3).map((item, i) => (
                                            <div key={i} className="flex gap-1">
                                                <span className="text-rose-400 text-[9px] mt-0.5 shrink-0">▸</span>
                                                <p className="text-xs leading-relaxed text-gray-700 dark:text-gray-300">
                                                    {item.point}
                                                </p>
                                            </div>
                                        ))}
                                    </div>
                                )}
                            </div>
                        )}

                        {/* Key events */}
                        {news.key_events && news.key_events.length > 0 && (
                            <div className="flex flex-wrap gap-1">
                                {news.key_events.map((e, i) => (
                                    <span key={i} className="rounded-full bg-slate-100 px-2 py-0.5 text-xs text-slate-600 dark:bg-slate-800 dark:text-slate-400">
                                        {e}
                                    </span>
                                ))}
                            </div>
                        )}

                        {/* Watch out */}
                        {news.watch_out && (
                            <div className="flex gap-1.5 rounded-lg bg-amber-50 dark:bg-amber-950/20 border border-amber-100 dark:border-amber-900/30 px-3 py-1.5">
                                <span className="text-amber-500 shrink-0 text-[11px] mt-0.5">⚠</span>
                                <p className="text-xs leading-relaxed text-amber-800 dark:text-amber-300">
                                    {news.watch_out}
                                </p>
                            </div>
                        )}
                    </div>
                )}

            </div>
            <p className="border-t border-slate-100 px-4 py-2 text-xs leading-relaxed text-slate-400 dark:border-slate-800 dark:text-slate-500">
                {copy.disclaimer}
            </p>
        </section>
    );
}
