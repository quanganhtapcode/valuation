'use client';

import { memo, useState, useCallback, useEffect } from 'react';
import { Card } from '@tremor/react';
import MarketChange from './MarketChange';
import StockLink from '@/components/StockLink';
import { TopMoverItem } from '@/lib/api';
import { siteConfig } from '@/config/siteConfig';
import { useLanguage } from '@/contexts/LanguageContext';
import { translations } from '@/lib/i18n/translations';
import { getTickerData } from '@/lib/stock/tickerCache';
import { localizedPath } from '@/lib/i18n/localePath';

interface MarketPulseProps {
    gainers: TopMoverItem[];
    losers: TopMoverItem[];
    isLoading?: boolean;
}

function sameMovers(a: TopMoverItem[], b: TopMoverItem[]): boolean {
    if (a === b) return true;
    if (!a || !b || a.length !== b.length) return false;
    for (let i = 0; i < a.length; i += 1) {
        const x = a[i];
        const y = b[i];
        if (!x || !y) return false;
        if (
            x.Symbol !== y.Symbol ||
            Number(x.CurrentPrice || 0) !== Number(y.CurrentPrice || 0) ||
            Number(x.ChangePricePercent || 0) !== Number(y.ChangePricePercent || 0) ||
            Number(x.Value || 0) !== Number(y.Value || 0)
        ) {
            return false;
        }
    }
    return true;
}

function MarketPulse({
    gainers,
    losers,
    isLoading
}: MarketPulseProps) {
    const { lang } = useLanguage();
    const [englishNames, setEnglishNames] = useState<Record<string, string>>({});

    useEffect(() => {
        if (lang !== 'en') return;
        let active = true;
        getTickerData().then((data) => {
            if (!active || !data?.tickers) return;
            const names = Object.fromEntries(
                data.tickers
                    .filter((ticker: { symbol?: string; en_name?: string }) => ticker.symbol && ticker.en_name)
                    .map((ticker: { symbol: string; en_name: string }) => [ticker.symbol, ticker.en_name]),
            );
            setEnglishNames(names);
        });
        return () => { active = false; };
    }, [lang]);

    return (
        <Card className="p-0 overflow-hidden border-tremor-border dark:border-dark-tremor-border shadow-sm">
            {/* Content Area */}
            <div className="p-0">
                <MarketList
                    items1={gainers}
                    items2={losers}
                    label1={translations[lang].common.gainers}
                    label2={translations[lang].common.losers}
                    isLoading={isLoading}
                    companyNames={lang === 'en' ? englishNames : undefined}
                    lang={lang}
                />
            </div>
        </Card>
    );
}

export default memo(
    MarketPulse,
    (prev, next) =>
        prev.isLoading === next.isLoading &&
        sameMovers(prev.gainers, next.gainers) &&
        sameMovers(prev.losers, next.losers),
);

function MarketList({
    items1,
    items2,
    label1,
    label2,
    isLoading,
    companyNames,
    lang,
}: {
    items1: TopMoverItem[],
    items2: TopMoverItem[],
    label1: string,
    label2: string,
    isLoading?: boolean,
    companyNames?: Record<string, string>,
    lang: 'vi' | 'en',
}) {
    const [subTab, setSubTab] = useState(0); // 0 or 1
    const items = subTab === 0 ? items1 : items2;

    const handleSubTabChange = useCallback((nextTab: 0 | 1) => {
        setSubTab((prev) => (prev === nextTab ? prev : nextTab));
    }, []);

    return (
        <div className="flex flex-col">
            {/* Flat header, matching the Watchlist card rather than a separate tab panel. */}
            <div className="flex items-center gap-2 px-4 py-3">
                <button
                    onClick={() => handleSubTabChange(0)}
                    className={`flex-1 rounded-lg px-2.5 py-1.5 text-sm font-medium transition-colors ${subTab === 0
                        ? 'bg-gray-100 text-gray-950 dark:bg-gray-800 dark:text-gray-50'
                        : 'text-gray-400 hover:bg-gray-50 hover:text-gray-700 dark:text-gray-500 dark:hover:bg-gray-800 dark:hover:text-gray-200'
                        }`}
                >
                    {label1}
                </button>
                <button
                    onClick={() => handleSubTabChange(1)}
                    className={`flex-1 rounded-lg px-2.5 py-1.5 text-sm font-medium transition-colors ${subTab === 1
                        ? 'bg-gray-100 text-gray-950 dark:bg-gray-800 dark:text-gray-50'
                        : 'text-gray-400 hover:bg-gray-50 hover:text-gray-700 dark:text-gray-500 dark:hover:bg-gray-800 dark:hover:text-gray-200'
                        }`}
                >
                    {label2}
                </button>
            </div>

            {/* List */}
            <div className="min-h-[300px] px-4 pb-2">
                {isLoading ? (
                    <div className="flex items-center justify-center h-40">
                        <div className="animate-spin rounded-full h-5 w-5 border-2 border-gray-300 border-t-blue-600" />
                    </div>
                ) : items.length > 0 ? (
                    <div className="flex flex-col">
                        {items.slice(0, 5).map((item) => (
                            <StockLink symbol={item.Symbol}
                                key={item.Symbol}
                                href={localizedPath(`/stock/${item.Symbol}`, lang)}
                                className="flex min-w-0 items-center justify-between gap-2 py-3 border-b border-gray-100 dark:border-gray-800/50 last:border-0 hover:bg-gray-50/80 dark:hover:bg-gray-800/40 transition-colors group"
                            >
                                <div className="flex min-w-0 items-center gap-2">
                                    <div className="shrink-0 relative size-9 rounded-full bg-white border border-tremor-border dark:border-dark-tremor-border dark:bg-gray-800 flex items-center justify-center p-0.5 group-hover:border-blue-200 transition-colors overflow-hidden">
                                        {/* eslint-disable-next-line @next/next/no-img-element */}
                                        <img
                                            src={siteConfig.stockLogoUrl(item.Symbol)}
                                            alt=""
                                            className="w-full h-full object-contain"
                                            onError={(e) => {
                                                const target = e.target as HTMLImageElement;
                                                if (!target.src.includes('/logos/')) {
                                                    target.src = `/logos/${item.Symbol}.jpg`;
                                                } else {
                                                    target.style.display = 'none';
                                                    target.nextElementSibling?.classList.remove('hidden');
                                                }
                                            }}
                                        />
                                        <span className="hidden w-full h-full bg-gray-100 dark:bg-gray-800 rounded-full flex items-center justify-center text-[10px] font-bold text-gray-500">
                                            {item.Symbol[0]}
                                        </span>
                                    </div>
                                    <span
                                        className="min-w-0 text-sm font-medium text-gray-700 dark:text-gray-300"
                                        title={companyNames?.[item.Symbol] || item.CompanyName}
                                    >
                                        {item.Symbol}
                                    </span>
                                </div>
                                <div className="flex shrink-0 items-center gap-2">
                                    <span className="text-sm font-semibold tabular-nums text-gray-900 dark:text-gray-100">
                                        {item.CurrentPrice?.toLocaleString('en-US')}
                                    </span>
                                    <MarketChange value={item.ChangePricePercent} />
                                </div>
                            </StockLink>
                        ))}
                    </div>
                ) : (
                    <div className="flex flex-col items-center justify-center h-32 text-gray-400">
                        <span className="text-xs">No data available</span>
                    </div>
                )}
            </div>

        </div>
    );
}
