import { useEffect, useState } from 'react';
import type { Lang } from '@/lib/i18n/translations';
import { getTickerData } from '@/lib/stock/tickerCache';

/** English company names by symbol, for APIs that return Vietnamese names only. Empty on Vietnamese pages. */
export function useEnglishNames(lang: Lang): Record<string, string> {
    const [names, setNames] = useState<Record<string, string>>({});

    useEffect(() => {
        if (lang === 'vi') return;
        let active = true;
        getTickerData().then((data) => {
            if (!active || !data?.tickers) return;
            setNames(Object.fromEntries(
                data.tickers
                    .filter((ticker: { symbol?: string; en_name?: string }) => ticker.symbol && ticker.en_name)
                    .map((ticker: { symbol: string; en_name: string }) => [ticker.symbol, ticker.en_name]),
            ));
        });
        return () => { active = false; };
    }, [lang]);

    return names;
}
