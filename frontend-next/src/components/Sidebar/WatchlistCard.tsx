'use client';

import { apiFetch } from '@/lib/api/fetch';

import { apiUrl } from '@/lib/api/core';

import { useState, useEffect, useCallback, useRef } from 'react';
import { Card } from '@tremor/react';
import { RiEqualizerLine, RiCloseLine, RiArrowRightSLine, RiSearchLine } from '@remixicon/react';
import { useWatchlist } from '@/contexts/WatchlistContext';
import { formatNumber, isTradingHours, PRICE_SYNC_INTERVAL_MS, IDLE_REFRESH_INTERVAL_MS } from '@/lib/api';
import { getTickerData } from '@/lib/stock/tickerCache';
import { siteConfig } from '@/config/siteConfig';
import { useLanguage } from '@/contexts/LanguageContext';
import { translations } from '@/lib/i18n/translations';
import StockLink from '@/components/StockLink';
import { localizedPath } from '@/lib/i18n/localePath';

interface ExternalWatchlistPrice {
    price: number;
    changePercent: number;
}

interface WatchlistCardProps {
    externalPrices?: Record<string, ExternalWatchlistPrice>;
    useExternalOnly?: boolean;
}

interface WatchItem {
    symbol: string;
    name: string;
    exchange: string;
    price: number;
    changePercent: number;
    loading: boolean;
}

interface TickerEntry {
    symbol: string;
    name: string;
    en_name?: string;
    exchange: string;
}

function StockLogo({ symbol }: { symbol: string }) {
    const [errored, setErrored] = useState(false);
    return (
        <div className="flex-shrink-0 w-9 h-9 rounded-full bg-white dark:bg-gray-800 border border-tremor-border dark:border-dark-tremor-border overflow-hidden flex items-center justify-center">
            {!errored ? (
                /* eslint-disable-next-line @next/next/no-img-element */
                <img
                    src={siteConfig.stockLogoUrl(symbol)}
                    alt={symbol}
                    className="w-full h-full object-contain p-0.5"
                    onError={() => setErrored(true)}
                />
            ) : (
                <span className="text-[9px] font-bold text-tremor-content dark:text-dark-tremor-content">
                    {symbol.slice(0, 2)}
                </span>
            )}
        </div>
    );
}

export default function WatchlistCard({ externalPrices = {}, useExternalOnly = false }: WatchlistCardProps) {
    const { lang } = useLanguage();
    const t = translations[lang].dashboard;
    const { watchlist, toggle, removeSymbol } = useWatchlist();
    const [items, setItems] = useState<WatchItem[]>([]);
    const [collapsed, setCollapsed] = useState(false);
    const [modalOpen, setModalOpen] = useState(false);
    const [searchQuery, setSearchQuery] = useState('');
    const [allTickers, setAllTickers] = useState<TickerEntry[]>([]);
    const searchRef = useRef<HTMLInputElement>(null);

    const enrichWithMeta = useCallback(async (symbols: string[]) => {
        const td = await getTickerData();
        return symbols.map(sym => {
            const t = td?.tickers?.find((t: TickerEntry) => t.symbol.toUpperCase() === sym);
            return {
                symbol: sym,
                name: (lang === 'en' ? t?.en_name : t?.name) || t?.name || sym,
                exchange: t?.exchange || '',
            };
        });
    }, [lang]);

    useEffect(() => {
        if (!modalOpen) return;
        getTickerData().then(td => {
            if (td?.tickers) setAllTickers(td.tickers);
        });
        setTimeout(() => searchRef.current?.focus(), 50);
    }, [modalOpen]);

    useEffect(() => {
        // eslint-disable-next-line react-hooks/set-state-in-effect
        if (watchlist.length === 0) { setItems([]); return; }

        // Create rows before starting either request: prices can return before
        // the ticker catalogue, and must not be applied to an empty list.
        setItems(prev => {
            const existing = new Map(prev.map(item => [item.symbol, item]));
            return watchlist.map(symbol => existing.get(symbol) ?? {
                symbol, name: symbol, exchange: '', price: 0, changePercent: 0, loading: true,
            });
        });

        let cancelled = false;
        enrichWithMeta(watchlist).then(metas => {
            if (cancelled) return;
            setItems(prev => {
                const map = new Map(prev.map(i => [i.symbol, i]));
                return metas.map(m => ({
                    ...m,
                    price: map.get(m.symbol)?.price ?? 0,
                    changePercent: map.get(m.symbol)?.changePercent ?? 0,
                    loading: map.has(m.symbol) ? map.get(m.symbol)!.loading : true,
                }));
            });
        });

        if (useExternalOnly) {
            return () => { cancelled = true; };
        }

        const ctrl = new AbortController();
        let timer: ReturnType<typeof setTimeout>;
        let retries = 0;
        const fetchPrices = async () => {
            let complete = false;
            try {
                const response = await apiFetch(apiUrl(`/market/prices?symbols=${watchlist.join(',')}`), { signal: ctrl.signal });
                if (!response.ok) throw new Error('Price request failed');
                const data: Record<string, { price: number; changePercent: number }> = await response.json();
                if (cancelled) return;
                complete = watchlist.every(symbol => data[symbol]?.price > 0);
                setItems(prev => prev.map(item => {
                    const snap = data[item.symbol];
                    if (!snap || snap.price <= 0) return item;
                    return { ...item, price: snap.price, changePercent: snap.changePercent, loading: false };
                }));
            } catch {
                if (cancelled) return;
            }

            if (!complete && retries < 5) {
                retries += 1;
                timer = setTimeout(fetchPrices, 2000);
            } else {
                if (!complete) setItems(prev => prev.map(item => ({ ...item, loading: false })));
                retries = 0;
                timer = setTimeout(fetchPrices, isTradingHours() ? PRICE_SYNC_INTERVAL_MS : IDLE_REFRESH_INTERVAL_MS);
            }
        };
        fetchPrices();
        return () => { cancelled = true; ctrl.abort(); clearTimeout(timer); };
    }, [watchlist, enrichWithMeta, useExternalOnly]);

    useEffect(() => {
        if (watchlist.length === 0 || Object.keys(externalPrices).length === 0) return;
        // eslint-disable-next-line react-hooks/set-state-in-effect
        setItems(prev => prev.map(item => {
            const snap = externalPrices[item.symbol];
            if (!snap) return item;
            return {
                ...item,
                price: snap.price,
                changePercent: snap.changePercent,
                loading: false,
            };
        }));
    }, [watchlist, externalPrices]);

    const q = searchQuery.trim().toUpperCase();
    const searchResults = q.length >= 1
        ? allTickers.filter(t =>
            t.symbol.toUpperCase().includes(q)
            || t.name.toUpperCase().includes(q)
            || (t.en_name || '').toUpperCase().includes(q),
        ).slice(0, 8)
        : [];

    const closeModal = () => { setModalOpen(false); setSearchQuery(''); };

    if (watchlist.length === 0 && !modalOpen) return (
        <Card className="p-0 overflow-hidden border-tremor-border dark:border-dark-tremor-border shadow-sm">
            <div className="px-4 py-3">
                <div className="flex items-center justify-between">
                    <span className="text-sm font-semibold text-tremor-content-strong dark:text-dark-tremor-content-strong">Watchlist</span>
                    <button type="button" onClick={() => setModalOpen(true)} className="p-1.5 rounded-md text-tremor-content hover:bg-tremor-background-muted dark:hover:bg-dark-tremor-background-muted transition-colors">
                        <RiEqualizerLine className="h-4 w-4" />
                    </button>
                </div>
                <p className="text-xs text-tremor-content dark:text-dark-tremor-content mt-1">{t.watchlistHint}</p>
            </div>
        </Card>
    );

    return (
        <>
            {watchlist.length > 0 && (
                <Card className="p-0 overflow-hidden border-tremor-border dark:border-dark-tremor-border shadow-sm">
                    <div className="flex items-center gap-1 px-4 py-3">
                        <button type="button" onClick={() => setCollapsed(v => !v)} className="flex items-center gap-1 flex-1 min-w-0 text-left">
                            <span className="text-sm font-semibold text-tremor-content-strong dark:text-dark-tremor-content-strong">Watchlist</span>
                            <RiArrowRightSLine className={`h-4 w-4 text-tremor-content dark:text-dark-tremor-content transition-transform duration-200 ${collapsed ? '' : 'rotate-90'}`} />
                        </button>
                        <button type="button" onClick={() => setModalOpen(true)} title={t.editWatchlist}
                            className="p-1.5 rounded-md text-tremor-content hover:text-tremor-content-strong hover:bg-tremor-background-muted dark:text-dark-tremor-content dark:hover:text-dark-tremor-content-strong dark:hover:bg-dark-tremor-background-muted transition-colors">
                            <RiEqualizerLine className="h-4 w-4" />
                        </button>
                    </div>
                    {!collapsed && (
                        <div className="divide-y divide-tremor-border dark:divide-dark-tremor-border">
                            {items.map(item => (
                                <div key={item.symbol} className="flex items-center gap-2 px-4 py-2.5">
                                    <StockLogo symbol={item.symbol} />
                                    <StockLink symbol={item.symbol}
                                        href={localizedPath(`/stock/${item.symbol}`, lang)}
                                        className="flex-1 min-w-0 hover:opacity-75 transition-opacity"
                                    >
                                        <div className="text-sm font-medium text-tremor-content-strong dark:text-dark-tremor-content-strong truncate leading-tight">{item.name}</div>
                                        <div className="flex items-center gap-1.5 text-xs text-tremor-content dark:text-dark-tremor-content">
                                            <span className="font-medium text-tremor-content-emphasis dark:text-dark-tremor-content-emphasis">{item.symbol}</span>
                                            {item.exchange && <><span>·</span><span>{item.exchange}</span></>}
                                        </div>
                                    </StockLink>
                                    <div className="flex-shrink-0 text-right">
                                        {item.loading ? (
                                            <div className="space-y-1">
                                                <div className="h-3 w-14 bg-tremor-background-muted dark:bg-dark-tremor-background-muted rounded animate-pulse" />
                                                <div className="h-2.5 w-10 bg-tremor-background-muted dark:bg-dark-tremor-background-muted rounded animate-pulse ml-auto" />
                                            </div>
                                        ) : (
                                            <>
                                                <div className="text-sm font-semibold text-tremor-content-strong dark:text-dark-tremor-content-strong tabular-nums">
                                                    {item.price > 0 ? formatNumber(item.price) : '--'}
                                                </div>
                                                <div className={`text-xs font-medium tabular-nums ${item.changePercent >= 0 ? 'text-emerald-600 dark:text-emerald-400' : 'text-red-500 dark:text-red-400'}`}>
                                                    {item.price > 0 ? `${item.changePercent > 0 ? '+' : ''}${item.changePercent.toFixed(2)}%` : '--'}
                                                </div>
                                            </>
                                        )}
                                    </div>
                                </div>
                            ))}
                        </div>
                    )}
                </Card>
            )}

            {modalOpen && (
                <div className="fixed inset-0 z-50 flex items-end sm:items-center justify-center">
                    <div className="absolute inset-0 bg-black/40 dark:bg-black/60" onClick={closeModal} />
                    <div className="relative flex max-h-[85vh] w-full flex-col overflow-hidden rounded-t-2xl bg-tremor-background shadow-xl dark:bg-dark-tremor-background sm:w-[560px] sm:rounded-2xl">
                        <div className="px-5 pt-5 pb-4 flex-shrink-0">
                            <div className="flex items-center justify-between"><h2 className="text-base font-semibold text-tremor-content-strong dark:text-dark-tremor-content-strong">Watchlist</h2><button type="button" onClick={closeModal} className="rounded-full p-1.5 text-tremor-content hover:bg-tremor-background-muted dark:text-dark-tremor-content dark:hover:bg-dark-tremor-background-muted" aria-label="Close"><RiCloseLine className="h-4 w-4" /></button></div>
                            <p className="text-xs text-tremor-content dark:text-dark-tremor-content mt-0.5">{t.watchlistHint}</p>
                            <div className="relative mt-3">
                                <RiSearchLine className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-tremor-content dark:text-dark-tremor-content pointer-events-none" />
                                <input
                                    ref={searchRef}
                                    value={searchQuery}
                                    onChange={e => setSearchQuery(e.target.value)}
                                    placeholder={t.searchStocks}
                                    className="w-full pl-9 pr-3 py-2 rounded-tremor-default border border-tremor-border dark:border-dark-tremor-border bg-tremor-background-muted dark:bg-dark-tremor-background-muted text-sm text-tremor-content-strong dark:text-dark-tremor-content-strong placeholder:text-tremor-content dark:placeholder:text-dark-tremor-content outline-none focus:ring-2 focus:ring-tremor-brand dark:focus:ring-dark-tremor-brand"
                                />
                            </div>
                        </div>
                        <div className="flex-1 overflow-y-auto min-h-0 px-5 pb-2">
                            <p className="mb-2 text-xs font-semibold uppercase tracking-wide text-tremor-content dark:text-dark-tremor-content">
                                {q ? t.searchResults : t.popularTickers}
                            </p>
                            <div className="overflow-hidden rounded-xl border border-tremor-border dark:border-dark-tremor-border">
                                {(q ? searchResults : allTickers.slice(0, 8)).map(entry => {
                                    const sym = entry.symbol.toUpperCase();
                                    const inList = watchlist.includes(sym);
                                    const localizedName = lang === 'en' && entry.en_name ? entry.en_name : entry.name;
                                    return <button key={sym} type="button" onClick={() => { toggle(sym); setSearchQuery(''); }} className="flex w-full items-center gap-3 border-b border-tremor-border px-3 py-2.5 text-left transition-colors last:border-0 hover:bg-tremor-background-muted dark:border-dark-tremor-border dark:hover:bg-dark-tremor-background-muted"><StockLogo symbol={sym} /><div className="min-w-0 flex-1"><div className="text-sm font-semibold text-tremor-content-strong dark:text-dark-tremor-content-strong">{sym}</div><div className="truncate text-xs text-tremor-content dark:text-dark-tremor-content">{localizedName}</div></div><span className={`rounded-full px-2.5 py-1 text-xs font-semibold ${inList ? 'bg-emerald-100 text-emerald-700 dark:bg-emerald-900/40 dark:text-emerald-400' : 'bg-blue-600 text-white'}`}>{inList ? t.added : t.add}</span></button>;
                                })}
                                {q && searchResults.length === 0 && <p className="px-3 py-6 text-center text-sm text-tremor-content dark:text-dark-tremor-content">{t.noMatchingTickers}</p>}
                            </div>
                            <p className="mb-2 mt-5 text-xs font-semibold uppercase tracking-wide text-tremor-content dark:text-dark-tremor-content">{t.yourWatchlist}</p>
                            <div className="divide-y divide-tremor-border dark:divide-dark-tremor-border">
                            {watchlist.length === 0 ? (
                                <p className="text-center text-sm text-tremor-content dark:text-dark-tremor-content py-8">{t.emptyWatchlist}</p>
                            ) : items.map(item => (
                                <div key={item.symbol} className="flex items-center gap-3 px-3 py-2.5">
                                    <StockLogo symbol={item.symbol} />
                                    <div className="flex-1 min-w-0">
                                        <div className="text-sm font-semibold text-tremor-content-strong dark:text-dark-tremor-content-strong">{item.symbol}</div>
                                        <div className="text-xs text-tremor-content dark:text-dark-tremor-content truncate">{item.name}</div>
                                    </div>
                                    <button type="button" onClick={() => removeSymbol(item.symbol)}
                                        className="flex-shrink-0 p-1.5 rounded-full text-tremor-content hover:text-red-500 hover:bg-red-50 dark:hover:bg-red-950/30 dark:hover:text-red-400 transition-colors"
                                        title={`${t.remove} ${item.symbol}`}>
                                        <RiCloseLine className="h-4 w-4" />
                                    </button>
                                </div>
                            ))}
                            </div>
                        </div>
                        <div className="px-5 py-4 flex-shrink-0 border-t border-tremor-border dark:border-dark-tremor-border">
                            <button type="button" onClick={closeModal}
                                className="w-full py-2.5 rounded-tremor-default bg-tremor-content-strong dark:bg-dark-tremor-content-strong text-white dark:text-gray-950 text-sm font-semibold hover:opacity-90 transition-opacity">
                                Done
                            </button>
                        </div>
                    </div>
                </div>
            )}
        </>
    );
}
