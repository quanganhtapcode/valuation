'use client';

import { RiSearchLine } from '@remixicon/react';
import { useRef, useState, type ReactNode } from 'react';
import StockLink from '@/components/StockLink';
import { localizedCopy } from '@/lib/i18n/copy';
import { localizedPath } from '@/lib/i18n/localePath';
import type { Lang } from '@/lib/i18n/translations';
import { currentExchange } from '@/lib/market/exchange';
import { searchTickers, tickerName, tickerSector, type ListedTicker } from '@/lib/stock/list';

const LIMIT = 50;

/** A search box over the full ticker list; `children` show while it is empty. */
export default function StockSearch({ lang, children }: { lang: Lang; children: ReactNode }) {
    const copy = localizedCopy[lang].components_StockList;
    const [query, setQuery] = useState('');
    const [tickers, setTickers] = useState<ListedTicker[] | null>(null);
    const [failed, setFailed] = useState(false);
    const loading = useRef(false);

    // The list is only downloaded once someone starts to search.
    const load = async () => {
        if (tickers || loading.current) return;
        loading.current = true;
        setFailed(false);
        try {
            const response = await fetch('/ticker_data.json');
            if (!response.ok) throw new Error(String(response.status));
            const data = await response.json();
            setTickers([...data.tickers, ...(data.etfs ?? [])]);
        } catch {
            setFailed(true);
        } finally {
            loading.current = false;
        }
    };

    const searching = query.trim() !== '';
    const found = searching && tickers ? searchTickers(tickers, query, lang) : [];
    const status = failed ? copy.failed
        : !tickers ? copy.loading
        : !found.length ? copy.empty
        : found.length > LIMIT ? copy.tooMany.replace('{count}', String(found.length)).replace('{limit}', String(LIMIT))
        : copy.found.replace('{count}', String(found.length));

    return (
        <>
            <div className="relative sm:max-w-md">
                <RiSearchLine aria-hidden="true" className="pointer-events-none absolute left-3 top-1/2 size-5 -translate-y-1/2 text-slate-400" />
                <input type="search" aria-label={copy.search} placeholder={copy.search} value={query} autoComplete="off"
                    onFocus={load} onChange={event => { setQuery(event.target.value); void load(); }}
                    className="h-10 w-full rounded-lg border border-slate-200 bg-white pl-10 pr-3 text-base text-slate-900 outline-none placeholder:text-slate-400 focus:border-blue-500 sm:text-sm dark:border-slate-800 dark:bg-slate-900 dark:text-slate-100" />
            </div>
            <p role="status" className={searching ? 'mt-3 text-xs text-slate-500 dark:text-slate-400' : 'sr-only'}>{searching ? status : ''}</p>
            {found.length > 0 && (
                <ul className="mt-2 divide-y divide-slate-100 overflow-hidden rounded-xl border border-slate-200 bg-white dark:divide-slate-800 dark:border-slate-800 dark:bg-slate-900">
                    {found.slice(0, LIMIT).map(ticker => (
                        <li key={ticker.symbol}>
                            <StockLink symbol={ticker.symbol} href={localizedPath(`/stock/${ticker.symbol}`, lang)}
                                className="flex items-center gap-3 px-4 py-2.5 text-sm hover:bg-slate-50 dark:hover:bg-slate-800/60">
                                <b className="min-w-11 shrink-0 font-semibold text-slate-900 dark:text-slate-100">{ticker.symbol}</b>
                                <span className="min-w-0 flex-1">
                                    <span className="block truncate text-slate-700 dark:text-slate-200">{tickerName(ticker, lang)}</span>
                                    <span className="block truncate text-xs text-slate-500 dark:text-slate-400">{tickerSector(ticker, lang) || copy.other}</span>
                                </span>
                                <small className="text-xs text-slate-500 dark:text-slate-400">{currentExchange(ticker.exchange)}</small>
                            </StockLink>
                        </li>
                    ))}
                </ul>
            )}
            <div hidden={searching} className="mt-4">{children}</div>
        </>
    );
}
