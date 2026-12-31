import { locales } from '@/lib/i18n/localePath';
import type { Lang } from '@/lib/i18n/translations';
import PageHeader from '@/components/layout/PageHeader';
import Link from 'next/link';
import { RiArrowDownSLine } from '@remixicon/react';
import StockSearch from '@/components/StockSearch';
import { tickers } from '../stock/[symbol]/tickerCatalog';
import { localizedCopy } from '@/lib/i18n/copy';
import { createLocalizedMetadata, getRequestLang, localizedPath, type LocalizedPageProps } from '@/lib/i18n/routing';
import { currentExchange } from '@/lib/market/exchange';
import { groupBySector, shortName } from '@/lib/stock/list';

// The exchange shown depends on the date of the HNX move.
export const revalidate = 86400;

const seo = (lang: Lang) => {
    const copy = localizedCopy[lang].components_StockList;
    return { title: copy.seoTitle, description: copy.seoDescription };
};

export const generateMetadata = ({ params }: LocalizedPageProps) =>
    createLocalizedMetadata(params, '/stocks', { vi: seo('vi'), en: seo('en'), cn: seo('cn') });

export default async function StocksPage({ params }: LocalizedPageProps) {
    const lang = await getRequestLang(params);
    const copy = localizedCopy[lang].components_StockList;
    const groups = groupBySector(tickers, lang, copy.other);

    return (
        <div className="min-h-screen text-slate-900 dark:text-slate-100">
            <div className="page-shell">
                <PageHeader title={copy.title} accent={copy.accent} color="amber"
                    subtitle={copy.intro.replace('{count}', tickers.length.toLocaleString(locales[lang])).replace('{sectors}', String(groups.length))} />
                <StockSearch lang={lang}>
                    {/* Closed sectors stay in the HTML, so every stock page is still linked. */}
                    <div className="divide-y divide-slate-200 overflow-hidden rounded-xl border border-slate-200 bg-white dark:divide-slate-800 dark:border-slate-800 dark:bg-slate-900">
                        {groups.map(({ sector, items }) => (
                            <details key={sector} className="group">
                                <summary className="flex cursor-pointer list-none items-center gap-3 px-4 py-3 hover:bg-slate-50 focus-visible:outline-2 focus-visible:-outline-offset-2 focus-visible:outline-blue-500 dark:hover:bg-slate-800/60 [&::-webkit-details-marker]:hidden">
                                    <h2 className="min-w-0 flex-1 text-sm font-medium text-slate-900 dark:text-slate-100">{sector}</h2>
                                    <span className="text-sm tabular-nums text-slate-500 dark:text-slate-400">{items.length}</span>
                                    <RiArrowDownSLine aria-hidden="true" className="size-5 shrink-0 text-slate-400 transition-transform group-open:rotate-180" />
                                </summary>
                                {/* Row styles sit on the list: it repeats about 1,600 times. */}
                                <ul className="grid gap-x-6 border-t border-slate-100 px-2 py-2 text-sm sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 dark:border-slate-800 [&_a:hover]:bg-slate-50 dark:[&_a:hover]:bg-slate-800/60 [&_a]:flex [&_a]:items-baseline [&_a]:gap-3 [&_a]:rounded-md [&_a]:px-2 [&_a]:py-2.5 [&_b]:w-11 [&_b]:shrink-0 [&_b]:font-semibold [&_b]:text-slate-900 dark:[&_b]:text-slate-100 [&_li]:min-w-0 [&_small]:text-xs [&_small]:text-slate-500 dark:[&_small]:text-slate-400 [&_span]:min-w-0 [&_span]:flex-1 [&_span]:truncate [&_span]:text-slate-600 dark:[&_span]:text-slate-300">
                                    {items.map(ticker => (
                                        <li key={ticker.symbol}>
                                            <Link href={localizedPath(`/stock/${ticker.symbol}`, lang)} prefetch={false}>
                                                <b>{ticker.symbol}</b> <span>{shortName(ticker, lang)}</span> <small>{currentExchange(ticker.exchange)}</small>
                                            </Link>
                                        </li>
                                    ))}
                                </ul>
                            </details>
                        ))}
                    </div>
                </StockSearch>
            </div>
        </div>
    );
}
