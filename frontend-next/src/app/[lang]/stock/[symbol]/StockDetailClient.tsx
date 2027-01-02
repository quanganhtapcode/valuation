'use client';

import { dataLang } from '@/lib/i18n/localePath';
import { apiFetch } from '@/lib/api/fetch';

import { apiUrl } from '@/lib/api/core';

import { useState, useEffect, useTransition, useCallback, type ReactNode } from 'react';
import dynamic from 'next/dynamic';
import { usePathname } from 'next/navigation';
import { completeStockNavigation } from '@/lib/stock/navigation';
import { formatNumber, formatPercentChange, getExcelExportUrl, subscribePricesStream } from '@/lib/api';
import type { StockApiData } from '@/lib/types';
import { useWatchlist } from '@/contexts/WatchlistContext';
import { RiStarFill, RiStarLine } from '@remixicon/react';
import styles from './page.module.css';
import { siteConfig } from '@/config/siteConfig';
import { useLanguage } from "@/contexts/LanguageContext";
import { translations } from "@/lib/i18n/translations";
import { profileToText } from '@/lib/stock/profileText';
import { quoteSessionDate } from '@/lib/market/liveCandle';
import { requestStockQuote } from '@/lib/stock/quoteRequest';
import { peekStockHistory, requestStockHistory, requestStockSummary, type HistoryPeriod } from '@/lib/stock/navigationData';
import { useDailyTechnical } from '@/lib/stock/technical';
import OverviewTab from '@/components/StockDetail/OverviewTab';
import { useHnxPhase } from '@/lib/market/useHnxPhase';

type StockTabId = 'overview' | 'financials' | 'holders' | 'valuation' | 'priceHistory' | 'analysis' | 'news' | 'technical';

/** Funds have no financial statements, sector peers, company news or valuation model. */
const ETF_TABS: readonly StockTabId[] = ['overview', 'priceHistory', 'technical'];

function TabLoading() {
    return (
        <div className="flex items-center justify-center p-10">
            <div className="spinner" />
        </div>
    );
}

const FinancialsTab = dynamic(() => import('@/components/StockDetail/FinancialsTab'), { loading: TabLoading });
const PriceHistoryTab = dynamic(() => import('@/components/StockDetail/PriceHistoryTab'), { loading: TabLoading });
const ValuationTab = dynamic(() => import('@/components/StockDetail/ValuationTab'), { loading: TabLoading });
const AnalysisTab = dynamic(() => import('@/components/StockDetail/AnalysisTab'), { loading: TabLoading });
const HoldersTab = dynamic(() => import('@/components/StockDetail/HoldersTab'), { loading: TabLoading });
const VciNewsFeed = dynamic(() => import('@/components/StockDetail/VciNewsFeed'), { loading: TabLoading });
const TechnicalTab = dynamic(() => import('@/components/StockDetail/TechnicalTab'), { loading: TabLoading });

function classNames(...classes: Array<string | false | undefined | null>) {
    return classes.filter(Boolean).join(' ');
}

function scheduleIdleWork(callback: () => void, timeout = 1200): () => void {
    if (typeof window !== 'undefined' && 'requestIdleCallback' in window) {
        const idleId = window.requestIdleCallback(callback, { timeout });
        return () => window.cancelIdleCallback(idleId);
    }

    const timer = globalThis.setTimeout(callback, Math.min(timeout, 300));
    return () => globalThis.clearTimeout(timer);
}

interface StockInfo {
    symbol: string;
    companyName: string;
    sector: string;
    exchange: string;
    overview?: {
        established?: string;
        listedDate?: string;
        employees?: number;
        website?: string;
        description?: string;
    };
}
interface PriceData {
    price: number;
    source?: 'summary' | 'history' | 'realtime';
    sessionDate?: string;
    change: number;
    changePercent: number;
    open: number;
    high: number;
    low: number;
    volume: number;
    value: number;
    ceiling: number;
    floor: number;
    ref: number;
    avgPrice?: number;
    orderbook?: {
        bid: Array<{ price: number; volume: number }>;
        ask: Array<{ price: number; volume: number }>;
    };
}

interface HistoricalData {
    time: string;
    open: number;
    high: number;
    low: number;
    close: number;
    volume: number;
}

const EMPTY_HISTORY: HistoricalData[] = [];
const HISTORY_PERIODS: readonly HistoryPeriod[] = ['1Y', '2Y', '5Y', 'ALL'];

/** Periodic refreshes usually return the same sessions; keeping the old array avoids redrawing charts. */
function sameHistory(a: readonly HistoricalData[], b: readonly HistoricalData[]) {
    return a.length === b.length && a.every((row, i) => row.time === b[i].time && row.open === b[i].open && row.high === b[i].high
        && row.low === b[i].low && row.close === b[i].close && row.volume === b[i].volume);
}

interface FinancialData {
    pe?: number;
    pb?: number;
    roe?: number;
    roa?: number;
    marketCap?: number;
    bookValue?: number;
    dividend?: number;
    sharesOutstanding?: number;
    netProfitMargin?: number;
    grossMargin?: number;
    debtToEquity?: number;
    currentRatio?: number;
}

export default function StockDetailClient({ initialStockInfo, isBank, isEtf, children }: {
    initialStockInfo: StockInfo;
    isBank: boolean;
    isEtf: boolean;
    /** Server-rendered summary. It stays in the first HTML for search engines and shows under Overview only. */
    children?: ReactNode;
}) {
    const symbol = initialStockInfo.symbol;
    const pathname = usePathname();
    useEffect(() => {
        // Only the newly mounted ticker may release the shared transition shell.
        const active = /^\/(vi|en|cn)\/stock\/([a-z0-9]+)\/?$/i.exec(pathname);
        if (active?.[2].toUpperCase() === symbol) completeStockNavigation(pathname);
    }, [pathname, symbol]);
    const { lang } = useLanguage()
    const t = translations[lang]
    const hnxPhase = useHnxPhase();

    const [stockInfo, setStockInfo] = useState<StockInfo | null>(initialStockInfo);
    const [storedPriceData, setPriceData] = useState<PriceData | null>(null);
    const [priceRequestSettled, setPriceRequestSettled] = useState(false);
    const [targetPrice, setTargetPrice] = useState<number | null>(null);
    const [financials, setFinancials] = useState<FinancialData | null>({});
    const [history, setHistory] = useState<{ symbol: string; rows: HistoricalData[] }>(() => {
        const cached = peekStockHistory(symbol);
        return { symbol, rows: (cached?.data || []).map(row => ({ ...row, time: row.time || row.date || '' })) };
    });
    const historicalData = history.symbol === symbol ? history.rows : EMPTY_HISTORY;
    // Historical closes supersede the undated summary, but never a live quote.
    const latest = historicalData[historicalData.length - 1];
    const previousClose = historicalData.length > 1 ? historicalData[historicalData.length - 2].close : latest?.open;
    const priceData: PriceData | null = storedPriceData?.source === 'realtime' ? storedPriceData
        : !priceRequestSettled ? null
        : latest && latest.close > 0 ? {
            ...storedPriceData, source: 'history', price: latest.close,
            change: latest.close - (previousClose || 0),
            changePercent: previousClose && previousClose > 0 ? (latest.close - previousClose) / previousClose * 100 : 0,
            open: latest.open, high: latest.high, low: latest.low, volume: latest.volume,
            ref: previousClose || 0, value: 0, ceiling: 0, floor: 0,
        } : storedPriceData;
    const [historyRequest, setHistoryRequest] = useState<{ symbol: string; period: HistoryPeriod }>({ symbol: '', period: '1Y' });
    const historyPeriod: HistoryPeriod = historyRequest.symbol === symbol ? historyRequest.period : '1Y';
    const [historyError, setHistoryError] = useState(false);
    const [isChartLoading, setIsChartLoading] = useState(true);
    /** Load at least `target`, or the next longer period when omitted. */
    const loadOlderHistory = useCallback((target?: HistoryPeriod) => {
        const current = HISTORY_PERIODS.indexOf(historyPeriod);
        const next = target ? HISTORY_PERIODS.indexOf(target) : current + 1;
        if (next <= current || next >= HISTORY_PERIODS.length) return;
        setIsChartLoading(true);
        setHistoryError(false);
        setHistoryRequest({ symbol, period: HISTORY_PERIODS[next] });
    }, [symbol, historyPeriod]);
    const [isDescExpanded, setIsDescExpanded] = useState(false);
    const [isLoading, setIsLoading] = useState(true);
    const [error, setError] = useState<string | null>(null);
    const [activeTab, setActiveTab] = useState<StockTabId>('overview');
    // Stays true while older sessions load, so the AI card is not reset and refetched.
    const [historySettled, setHistorySettled] = useState(false);
    const primaryReady = priceRequestSettled && historySettled;
    const dailyTechnical = useDailyTechnical(
        symbol,
        activeTab === 'technical' || (activeTab === 'overview' && primaryReady),
    );
    const [visitedTabs, setVisitedTabs] = useState<Set<StockTabId>>(new Set<StockTabId>(['overview']));
    const [, startTransition] = useTransition();
    const [financialPeriod, setFinancialPeriod] = useState<'quarter' | 'year'>('quarter');
    const [rawOverviewData, setRawOverviewData] = useState<StockApiData | null>(null);
    const [news, setNews] = useState<any[]>([]);

    const handleTabChange = useCallback((nextTab: StockTabId) => {
        if (nextTab === activeTab) return;
        startTransition(() => {
            setActiveTab(nextTab);
            setVisitedTabs(prev => new Set(prev).add(nextTab));
        });
    }, [activeTab, startTransition]);

    const handleDownloadExcel = useCallback(async () => {
        if (!symbol) return;
        // Open during the click gesture so the asynchronous API lookup is not
        // blocked as a popup. The backend owns storage and download URL selection.
        const downloadWindow = window.open('about:blank', '_blank');
        if (downloadWindow) downloadWindow.opener = null;
        const url = await getExcelExportUrl(symbol);
        if (!url) {
            downloadWindow?.close();
            return;
        }
        if (downloadWindow) downloadWindow.location.replace(url);
        else window.location.assign(url);
    }, [symbol]);

    // 1. Fetch Static Data & Parallel Pre-fetching
    useEffect(() => {
        if (!symbol) return;

        const controller = new AbortController();
        const idleCleanups: Array<() => void> = [];

        async function loadData() {
            setIsLoading(true);
            setError(null);

            try {
                // Start realtime price request immediately so it runs in parallel
                // with ticker/overview fetching instead of waiting for them.
                void requestStockQuote(symbol)
                    .then(priceRes => {
                        if (!controller.signal.aborted && priceRes && priceRes.success) {
                            const data = priceRes.data || priceRes;

                            // Backend normalizes all prices to full VND
                            const newPrice = data.current_price || data.price || 0;
                            const ob = data.orderbook;

                            // Only update price if we got a valid realtime price
                            // Preserve history-based open/high/low/change if API doesn't provide them
                            // Before the first trade, the provider can substitute the
                            // reference price for a missing last price. Keep the close.
                            const referenceOnly = data.volume === 0
                                && newPrice === (data.ref_price || data.ref)
                                && !((data.high ?? 0) > 0) && !((data.low ?? 0) > 0);
                            if (newPrice > 0 && !referenceOnly) {
                                // A stream quote received during this request is newer.
                                setPriceData(prev => prev?.source === 'realtime' ? (
                                    prev.sessionDate === quoteSessionDate() && prev.ref === (data.ref_price || data.ref)
                                        ? { ...prev, ceiling: prev.ceiling || data.ceiling || 0, floor: prev.floor || data.floor || 0 }
                                        : prev
                                ) : ({
                                    open: 0, high: 0, low: 0, volume: 0, value: 0,
                                    ...prev,
                                    source: 'realtime',
                                    sessionDate: quoteSessionDate(),
                                    price: newPrice,
                                    change: data.price_change ?? 0,
                                    changePercent: data.price_change_percent ?? 0,
                                    // Only overwrite these if API provides them (non-zero)
                                    ...(data.open !== undefined && data.open > 0 && { open: data.open }),
                                    ...(data.high !== undefined && data.high > 0 && { high: data.high }),
                                    ...(data.low !== undefined && data.low > 0 && { low: data.low }),
                                    ...(data.volume !== undefined && data.volume > 0 && { volume: data.volume }),
                                    ceiling: data.ceiling || 0,
                                    floor: data.floor || 0,
                                    ref: data.ref_price || data.ref || 0,
                                    ...(ob && {
                                        orderbook: {
                                            bid: (ob.bid || []).slice(0, 3).map((b: any) => ({ price: b?.price || 0, volume: b?.volume || 0 })),
                                            ask: (ob.ask || []).slice(0, 3).map((a: any) => ({ price: a?.price || 0, volume: a?.volume || 0 })),
                                        },
                                    }),
                                }));
                            }
                        }
                    })
                    .finally(() => {
                        if (!controller.signal.aborted) setPriceRequestSettled(true);
                    });

                // Retry a missing profile independently; never queue it behind summary.
                if (!initialStockInfo.overview?.description) apiFetch(apiUrl(`/companies/${symbol}/description?lang=${dataLang(lang)}`), { signal: controller.signal })
                    .then(r => r.ok ? r.json() : null)
                    .then(res => {
                        if (res?.available && typeof res.profile === 'string') {
                            const description = profileToText(res.profile);
                            if (!description) return;
                            setStockInfo(prev => prev ? {
                                ...prev,
                                overview: { ...prev.overview, description },
                            } : prev);
                        }
                    })
                    .catch(err => {
                        if (!controller.signal.aborted) console.error('[Company profile API] Error:', err);
                    });


                // Identity and company profile are already present in server-rendered HTML.
                const stockRes = await requestStockSummary(symbol);
                if (controller.signal.aborted) return;

                // --- Process Stock Data from DB (fast) ---
                let currentPriceValue = 0;
                if (stockRes) {
                    const data = stockRes.data || stockRes;
                    // current_price is normalized to full VND by the backend
                    currentPriceValue = data.current_price || data.price || data.close || 0;
                    const tp = data.target_price ?? data.targetPrice ?? null;
                    if (tp) setTargetPrice(Number(tp));
                    setFinancials({
                        pe: data.pe,
                        pb: data.pb,
                        roe: data.roe,
                        roa: data.roa,
                        marketCap: data.market_cap || data.marketCap,
                        bookValue: data.bvps || data.bookValue,
                        dividend: data.dividend_per_share || data.dividend,
                        sharesOutstanding: data.shares_outstanding || data.sharesOutstanding,
                        netProfitMargin: data.after_tax_margin ?? data.net_margin ?? data.netProfitMargin,
                        grossMargin: data.gross_margin ?? data.grossMargin,
                        debtToEquity: data.debt_to_equity ?? data.debtToEquity ?? data.de,
                        currentRatio: data.current_ratio ?? data.currentRatio,
                    });
                    // The summary API does not identify whether EPS/BVPS are reported
                    // values or values derived from price multiples. Do not seed derived
                    // per-share figures into the Financials tab.
                    const overviewWithoutDerivedPerShareValues = Object.fromEntries(
                        Object.entries(data).filter(([key]) => key !== 'eps' && key !== 'bvps'),
                    ) as unknown as StockApiData;
                    setRawOverviewData(overviewWithoutDerivedPerShareValues);

                    // Update description from DB if available (faster than fallback fetch)
                    const description = profileToText(data.company_profile || data.overview?.description);
                    if (description && !initialStockInfo.overview?.description) {
                        setStockInfo(prev => ({
                            ...prev!,
                            overview: { description }
                        }));
                    }

                    // Save summary as a fallback while the current quote is loading.
                    setPriceData(prev => prev?.source === 'realtime' || prev?.source === 'history' ? prev : {
                        source: 'summary',
                        price: currentPriceValue,
                        change: data.price_change || data.change || 0,
                        changePercent: data.price_change_percent || data.changePercent || data.pctChange || 0,
                        open: 0,
                        high: 0,
                        low: 0,
                        volume: 0,
                        value: 0,
                        ceiling: 0,
                        floor: 0,
                        ref: 0,
                    });
                }

                // Render company information independently of the current quote.
                setIsLoading(false);

                // PHASE 2: Non-critical overview enrichments. Keep them off the
                // critical path so first paint is not competing with extra API calls.
                idleCleanups.push(scheduleIdleWork(() => {
                    apiFetch(apiUrl(`/stocks/${symbol}/news?compact=1`), { signal: controller.signal })
                        .then(r => r.ok ? r.json() : null)
                        .then(res => {
                            const newsData = res?.data || res;
                            if (Array.isArray(newsData) && newsData.length > 0) {
                                setNews(newsData.slice(0, 8));
                            }
                        })
                        .catch(err => {
                            if (!controller.signal.aborted) console.error('[News API] Error:', err);
                        });

                }));

            } catch (err) {
                console.error('Error loading static data:', err);
                setError('Failed to load stock data');
                setIsLoading(false);
            }
        }

        loadData();

        return () => {
            idleCleanups.forEach(cleanup => cleanup());
            controller.abort();
        };
    }, [symbol, lang, initialStockInfo]);

    // ── WebSocket: Real-time price stream (VCI) ────────────────────────────
    useEffect(() => {
        if (!symbol) return;

        const unsub = subscribePricesStream({
            onData: (data: any) => {
                // data shape: { SYM: { c, ref, vo, orderbook } }
                if (!data || typeof data !== 'object') return;
                const symData = data[symbol];
                if (!symData) return;

                const c = symData.c;       // current price
                const ref = symData.ref;   // reference price
                const vo = symData.vo;     // volume
                const ob = symData.orderbook;

                if (c == null && ref == null) return;

                const refPrice = ref ?? 0;
                // An opening snapshot with no trades is a reference quote.
                const referenceOnly = vo === 0 && c === ref;
                const curPrice = referenceOnly ? 0 : (c ?? 0);
                const change = refPrice > 0 ? curPrice - refPrice : 0;
                const changePercent = refPrice > 0 ? (change / refPrice) * 100 : 0;

                setPriceData(prev => {
                    const obFormatted = ob ? {
                        bid: (ob.bid || []).slice(0, 3).map((b: any) => ({ price: b?.price || 0, volume: b?.volume || 0 })),
                        ask: (ob.ask || []).slice(0, 3).map((a: any) => ({ price: a?.price || 0, volume: a?.volume || 0 })),
                    } : undefined;

                    if (!prev) {
                        // Bootstrap from WS snapshot before HTTP fetch completes
                        if (curPrice <= 0) return prev;
                        return {
                            source: curPrice > 0 ? 'realtime' : undefined,
                            sessionDate: curPrice > 0 ? quoteSessionDate() : undefined,
                            price: curPrice,
                            change,
                            changePercent,
                            open: 0, high: 0, low: 0,
                            volume: vo ?? 0,
                            value: 0, ceiling: symData.cei || 0, floor: symData.flo || 0,
                            ref: refPrice,
                            ...(obFormatted && { orderbook: obFormatted }),
                        };
                    }
                    const sameSession = prev.sessionDate === quoteSessionDate() && (!refPrice || prev.ref === refPrice);
                    return {
                        ...prev,
                        ceiling: symData.cei || (sameSession ? prev.ceiling : 0),
                        floor: symData.flo || (sameSession ? prev.floor : 0),
                        ...(curPrice > 0 && { price: curPrice, source: 'realtime' as const, sessionDate: quoteSessionDate() }),
                        ...(refPrice > 0 && { ref: refPrice }),
                        ...(vo != null && { volume: vo }),
                        ...(obFormatted && { orderbook: obFormatted }),
                        ...(curPrice > 0 && refPrice > 0 && { change, changePercent }),
                    };
                });
            },
            onStatus: (status) => {
                // Optional: could show a subtle indicator when WS is live
                if (process.env.NODE_ENV === 'development') {
                    console.log(`[WS Prices] ${symbol}: ${status}`);
                }
            },
        });

        return () => {
            unsub();
        };
    }, [symbol]);

    // Load the visible year first; older sessions are requested only on demand.
    useEffect(() => {
        if (!symbol) return;
        const controller = new AbortController();

        let fetching = false;
        let retryTimer: ReturnType<typeof setTimeout> | undefined;
        let retryDelay = 2_000;
        async function loadHistory() {
            if (fetching || controller.signal.aborted) return;
            fetching = true;
            try {
                const json = await requestStockHistory(symbol, historyPeriod);
                if (!json) throw new Error('History snapshot unavailable');
                if (!controller.signal.aborted) {
                    const rawData = json.data || [];
                    if (Array.isArray(rawData) && !controller.signal.aborted) {
                        const mapped = rawData.map((d: any) => ({
                            time: d.time || d.date,
                            open: d.open,
                            high: d.high,
                            low: d.low,
                            close: d.close,
                            volume: d.volume,
                        }));
                        // Sort by date ascending to ensure proper charting
                        mapped.sort((a: any, b: any) => new Date(a.time).getTime() - new Date(b.time).getTime());
                        setHistory(prev => prev.symbol === symbol && sameHistory(prev.rows, mapped) ? prev : { symbol, rows: mapped });
                        setHistoryError(false);
                        retryDelay = 2_000;
                        clearTimeout(retryTimer);
                    }
                }
            } catch (e) {
                if (!controller.signal.aborted) {
                    console.error("Fetch history failed", e);
                    setHistoryError(true);
                    clearTimeout(retryTimer);
                    retryTimer = setTimeout(() => { void loadHistory(); }, retryDelay);
                    retryDelay = Math.min(retryDelay * 2, 15_000);
                }
            } finally {
                fetching = false;
                if (!controller.signal.aborted) {
                    setIsChartLoading(false);
                    setHistorySettled(true);
                }
            }
        }
        // The chart is visible on arrival; start its request alongside the quote.
        void loadHistory();
        const refreshVisibleHistory = () => {
            if (document.visibilityState === 'visible') void loadHistory();
        };
        const refreshTimer = window.setInterval(refreshVisibleHistory, 30_000);
        document.addEventListener('visibilitychange', refreshVisibleHistory);
        window.addEventListener('focus', refreshVisibleHistory);
        return () => {
            window.clearInterval(refreshTimer);
            clearTimeout(retryTimer);
            document.removeEventListener('visibilitychange', refreshVisibleHistory);
            window.removeEventListener('focus', refreshVisibleHistory);
            controller.abort();
        };
    }, [symbol, historyPeriod]);

    // Watchlist Logic (via global context — syncs across sidebar)
    const { toggle: toggleWatchlist, isWatched } = useWatchlist();
    const isWatchlisted = isWatched(symbol);

    if (error) {
        return (
            <>
            <div className={styles.container}>
                <div className={styles.error}>
                    <span>⚠️ {error}</span>
                </div>
            </div>
            {children}
            </>
        );
    }

    return (
        <>
        <div className={styles.container}>
            {hnxPhase === 'halted' && stockInfo?.exchange === 'HNX' && (
                <p role="status" className="mb-3 rounded-lg border border-amber-200 bg-amber-50 px-3 py-2 text-sm text-amber-800 dark:border-amber-900 dark:bg-amber-950/40 dark:text-amber-200">
                    {t.stock.hnxHalted}
                </p>
            )}
            {/* ── Stock quote header ───────────────────────────────── */}
            <section aria-busy={isLoading} className="overflow-hidden rounded-xl border border-slate-200 bg-white shadow-sm dark:border-slate-800 dark:bg-[#111827]">
                <div className="flex items-start justify-between gap-3 px-3 py-2 sm:gap-4 sm:px-6 sm:py-3 md:py-2.5">
                    <div className="flex min-w-0 items-start gap-3">
                    <div className="relative flex h-8 w-8 shrink-0 sm:h-10 sm:w-10 items-center justify-center overflow-hidden rounded-lg border border-slate-200 bg-white dark:border-slate-700 dark:bg-slate-800 md:h-9 md:w-9">
                        {/* eslint-disable-next-line @next/next/no-img-element */}
                        <img
                            src={siteConfig.stockLogoUrl(symbol)}
                            alt={symbol}
                            className="h-full w-full object-contain p-1"
                            onError={(e) => {
                                const t = e.target as HTMLImageElement;
                                if (!t.src.includes('/logos/')) { t.src = `/logos/${symbol}.jpg`; }
                                else { t.style.display = 'none'; }
                            }}
                        />
                        <div className="absolute inset-0 flex items-center justify-center rounded-lg text-[11px] font-bold text-white"
                            style={{ background: 'linear-gradient(135deg,#2563eb,#3b82f6)', zIndex: -1 }}>
                            {symbol.slice(0, 2)}
                        </div>
                    </div>

                    <div className="min-w-0">
                        <div className="flex flex-wrap items-center gap-2">
                        <h1 className="text-xl font-bold tracking-tight text-slate-950 dark:text-white md:text-lg">{symbol}</h1>
                        {(stockInfo?.exchange || stockInfo?.sector) && (
                            <div className="flex items-center gap-1.5 text-xs text-slate-500 dark:text-slate-400">
                                {stockInfo?.exchange && (
                                    <span className="rounded-md border border-slate-300 px-1.5 py-0.5 font-semibold leading-none dark:border-slate-600">
                                        {stockInfo.exchange}
                                    </span>
                                )}
                                {stockInfo?.exchange && stockInfo?.sector && (
                                    <span className="hidden text-slate-300 dark:text-slate-600 sm:inline">·</span>
                                )}
                                {stockInfo?.sector && (
                                    <span className="hidden max-w-[180px] truncate sm:inline">{stockInfo.sector}</span>
                                )}
                            </div>
                        )}
                        </div>
                        <p className="mt-0.5 truncate text-xs text-slate-500 sm:mt-1 sm:text-sm dark:text-slate-400 md:text-[13px]">{stockInfo?.companyName || '—'}</p>
                    </div>
                    </div>

                    <button
                        type="button"
                        onClick={() => toggleWatchlist(symbol)}
                        title={isWatchlisted ? t.stock.removeWatchlist : t.stock.addWatchlist}
                        className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg border border-slate-200 text-slate-500 transition-colors hover:border-amber-200 hover:bg-amber-50 dark:border-slate-700 dark:hover:border-amber-900 dark:hover:bg-amber-950/40"
                    >
                        {isWatchlisted
                            ? <RiStarFill className="h-4.5 w-4.5 text-amber-400" />
                            : <RiStarLine className="h-4.5 w-4.5 text-slate-400 dark:text-slate-500 hover:text-amber-400" />}
                    </button>
                </div>

                <div className="min-h-[64px] sm:min-h-[108px] md:min-h-[96px]">
                {priceData ? (() => {
                    const isCeiling = priceData.ceiling > 0 && priceData.price >= priceData.ceiling;
                    const isFloor = priceData.floor > 0 && priceData.price <= priceData.floor;
                    const isUp = priceData.change > 0;
                    const isDown = priceData.change < 0;
                    const isRef = !isUp && !isDown && priceData.ref > 0;

                    const priceColor = isCeiling ? '#9333ea' : isFloor ? '#0891b2'
                        : isUp ? '#16a34a' : isDown ? '#ef4444' : isRef ? '#d97706' : '#0f172a';
                    const changeColor = isUp ? '#16a34a' : isDown ? '#ef4444' : '#d97706';

                    const targetPct = targetPrice && priceData.price > 0
                        ? ((targetPrice - priceData.price) / priceData.price * 100)
                        : null;

                    // formatPercentChange already adds sign, so only prepend + for positive to avoid ++
                    const pctStr = formatPercentChange(priceData.changePercent);
                    const changeStr = `${isUp ? '+' : ''}${formatNumber(priceData.change)}`;

                    return (
                        <>
                            <div className="grid grid-cols-[minmax(0,1fr)_auto] items-end gap-2 border-t border-slate-100 px-3 py-2 dark:border-slate-800 sm:gap-5 sm:px-6 sm:py-4 md:py-3">
                            <div className="min-w-0">
                                <div className="flex flex-wrap items-baseline gap-x-3 gap-y-1">
                                    <span className="text-[1.75rem] font-bold leading-none tracking-tight tabular-nums sm:text-[2.75rem] md:text-[2.5rem]" style={{ color: priceColor }}>
                                        {formatNumber(priceData.price)}
                                    </span>
                                    <div className="flex items-baseline gap-1.5 font-bold tabular-nums" style={{ color: changeColor }}>
                                        <span className="text-base">{pctStr}</span>
                                        <span className="text-xs font-semibold opacity-75">({changeStr})</span>
                                    </div>
                                </div>
                            </div>

                            <div className="flex max-w-[154px] flex-col items-end gap-1.5 sm:max-w-none sm:gap-2">
                                {targetPct !== null && (
                                    <div className="flex items-center gap-1.5 rounded-full border px-2.5 py-1 text-xs font-semibold"
                                        style={{
                                            background: targetPct >= 0 ? 'rgba(22,163,74,0.08)' : 'rgba(239,68,68,0.08)',
                                            borderColor: targetPct >= 0 ? 'rgba(22,163,74,0.25)' : 'rgba(239,68,68,0.25)',
                                            color: targetPct >= 0 ? '#16a34a' : '#ef4444',
                                        }}>
                                        <span className="text-[10px] font-medium text-slate-400 dark:text-slate-500">{t.stock.upside}</span>
                                        <span>{targetPct >= 0 ? '▲' : '▼'} {Math.abs(targetPct).toFixed(1)}%</span>
                                    </div>
                                )}
                                {financials?.sharesOutstanding ? (
                                    <div className="text-xs text-slate-400 dark:text-slate-500">
                                        {t.stock.shares} <span className="font-medium tabular-nums text-slate-600 dark:text-slate-300">{formatNumber(financials.sharesOutstanding)}</span>
                                    </div>
                                ) : null}
                            </div>
                            </div>

                        </>
                    );
                })() : (
                    <div aria-hidden="true" className="border-t border-slate-100 px-5 py-4 dark:border-slate-800 sm:px-6">
                        <div className="h-10 w-48 animate-pulse rounded bg-slate-100 dark:bg-slate-800" />
                    </div>
                )}
                </div>

                <div className="sticky top-[60px] z-20 border-t border-slate-200 bg-white dark:border-slate-800 dark:bg-[#111827] md:top-[68px]">
                    <nav className="flex overflow-x-auto px-3 scrollbar-hide" aria-label={t.stock.navLabel}>
                        {[
                            { id: 'overview', label: t.stock.tabs.overview },
                            { id: 'financials', label: t.stock.tabs.financials },
                            { id: 'holders', label: t.stock.tabs.holders },
                            { id: 'priceHistory', label: t.stock.tabs.priceHistory },
                            { id: 'news', label: t.stock.tabs.news },
                            { id: 'analysis', label: t.stock.tabs.peers },
                            { id: 'technical', label: t.stock.tabs.technical },
                            { id: 'valuation', label: t.stock.tabs.valuation },
                        ].filter(tab => !isEtf || ETF_TABS.includes(tab.id as StockTabId)).map(tab => (
                            <button
                                key={tab.id}
                                type="button"
                                onClick={() => handleTabChange(tab.id as StockTabId)}
                                className={classNames(
                                    'inline-flex items-center whitespace-nowrap border-b-2 px-3 py-2.5 text-sm sm:px-3.5 sm:py-3.5 font-medium transition-colors focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-[-4px] focus-visible:outline-blue-600 md:py-2.5',
                                    activeTab === tab.id
                                        ? 'border-blue-600 text-blue-700 dark:text-blue-400'
                                        : 'border-transparent text-slate-500 hover:bg-blue-50 hover:text-blue-700 dark:text-slate-400 dark:hover:bg-blue-950/40 dark:hover:text-blue-300'
                                )}
                                aria-current={activeTab === tab.id ? 'page' : undefined}
                            >
                                {tab.label}
                            </button>
                        ))}
                    </nav>
                </div>
            </section>

            {/* Main Content with Persistent Tabs (Lazy Loaded) */}
            <div className={styles.mainContentFull}>
                {/* Overview - Always keep mounted if visited, typically visited first */}
                <div className={activeTab !== 'overview' ? 'hidden' : undefined}>
                    <OverviewTab
                        symbol={symbol}
                        stockInfo={stockInfo}
                        priceData={priceData}
                        financials={financials}
                        targetPrice={targetPrice}
                        isDescExpanded={isDescExpanded}
                        setIsDescExpanded={setIsDescExpanded}
                        historicalData={historicalData}
                        onLoadOlderHistory={loadOlderHistory}
                        isLoading={isChartLoading}
                        primaryReady={primaryReady}
                        dailyTechnical={dailyTechnical}
                        news={news}
                        isBank={isBank}
                        isEtf={isEtf}
                    />
                </div>

                {/* Financials Tab - Lazy & Persistent */}
                {visitedTabs.has('financials') && (
                    <div className={activeTab === 'financials' ? 'block' : 'hidden'}>
                        <FinancialsTab
                            symbol={symbol}
                            period={financialPeriod}
                            setPeriod={setFinancialPeriod}
                            initialOverviewData={rawOverviewData}
                            onDownloadExcel={handleDownloadExcel}
                        />
                    </div>
                )}

                {/* Holders Tab - Lazy & Persistent */}
                {visitedTabs.has('holders') && (
                    <div className={activeTab === 'holders' ? 'block' : 'hidden'}>
                        <HoldersTab symbol={symbol} />
                    </div>
                )}

                {/* Price History Tab - Lazy & Persistent */}
                {visitedTabs.has('priceHistory') && (
                    <div className={activeTab === 'priceHistory' ? 'block' : 'hidden'}>
                        <PriceHistoryTab
                            key={symbol}
                            symbol={symbol}
                            data={historicalData}
                            isLoading={isChartLoading}
                            hasError={historyError}
                            onLoadOlderHistory={loadOlderHistory}
                        />
                    </div>
                )}

                {/* News Tab - Lazy & Persistent */}
                {visitedTabs.has('news') && (
                    <div className={activeTab === 'news' ? 'block' : 'hidden'}>
                        <VciNewsFeed symbol={symbol} />
                    </div>
                )}

                {/* Valuation Tab - Lazy & Persistent */}
                {visitedTabs.has('valuation') && (
                    <div className={activeTab === 'valuation' ? 'block' : 'hidden'}>
                        <ValuationTab
                            key={symbol}
                            symbol={symbol}
                            currentPrice={priceData?.price || 0}
                            isBank={isBank}
                        />
                    </div>
                )}

                {/* Analysis Tab - Lazy & Persistent */}
                {visitedTabs.has('analysis') && (
                    <div className={activeTab === 'analysis' ? 'w-full space-y-4' : 'hidden'}>
                        <AnalysisTab
                            symbol={symbol}
                            sector={stockInfo?.sector || 'Unknown'}
                            initialPeers={null}
                            isLoading={false}
                        />
                    </div>
                )}

                {/* Technical Tab - Lazy & Persistent */}
                {visitedTabs.has('technical') && (
                    <div className={activeTab === 'technical' ? 'block' : 'hidden'}>
                        <TechnicalTab symbol={symbol} currentPrice={priceData?.price} history={historicalData} dailyTechnical={dailyTechnical} onLoadHistory={loadOlderHistory} />
                    </div>
                )}
            </div>
        </div>
        <div className={activeTab === 'overview' ? undefined : 'hidden'}>{children}</div>
        </>
    );
}
