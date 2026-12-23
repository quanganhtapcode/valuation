import Link from 'next/link';
import { tickers } from '../stock/[symbol]/tickerCatalog';
import { localizedCopy } from '@/lib/i18n/copy';
import { createLocalizedMetadata, getRequestLang, localizedPath, type LocalizedPageProps } from '@/lib/i18n/routing';
import { currentExchange } from '@/lib/market/exchange';
import { groupBySector, tickerName } from '@/lib/stock/list';

// The exchange shown depends on the date of the HNX move.
export const revalidate = 3600;

const seo = (lang: 'vi' | 'en') => {
    const copy = localizedCopy[lang].components_StockList;
    return { title: copy.seoTitle, description: copy.seoDescription };
};

export const generateMetadata = ({ params }: LocalizedPageProps) =>
    createLocalizedMetadata(params, '/stocks', { vi: seo('vi'), en: seo('en') });

export default async function StocksPage({ params }: LocalizedPageProps) {
    const lang = await getRequestLang(params);
    const copy = localizedCopy[lang].components_StockList;
    const groups = groupBySector(tickers, lang, copy.other);

    return (
        <div className="mx-auto max-w-6xl px-4 py-6 text-sm sm:px-6">
            <h1 className="text-2xl font-bold tracking-tight text-slate-950 dark:text-white">{copy.title}</h1>
            <p className="mt-2 text-slate-600 dark:text-slate-300">
                {copy.intro.replace('{count}', tickers.length.toLocaleString(lang === 'vi' ? 'vi-VN' : 'en-US'))}
            </p>
            <nav aria-label={copy.sectors} className="mt-5 flex flex-wrap gap-2">
                {groups.map(({ sector, items }, index) => (
                    <a key={sector} href={`#s${index + 1}`} className="rounded-full border border-slate-200 px-3 py-1 text-xs text-slate-700 hover:bg-slate-100 dark:border-slate-700 dark:text-slate-200 dark:hover:bg-slate-800">
                        {sector} ({items.length})
                    </a>
                ))}
            </nav>
            {groups.map(({ sector, items }, index) => (
                <section key={sector} id={`s${index + 1}`} className="mt-8 scroll-mt-24">
                    <h2 className="text-base font-semibold text-slate-900 dark:text-slate-50">{sector}</h2>
                    {/* Row styles sit on the list: it repeats about 1,600 times. */}
                    <ul className="mt-3 grid gap-x-6 gap-y-2 sm:grid-cols-2 lg:grid-cols-3 [&_a:hover]:underline [&_a]:block [&_a]:truncate [&_a]:text-slate-600 dark:[&_a]:text-slate-300 [&_b]:font-semibold [&_b]:text-blue-700 dark:[&_b]:text-blue-400 [&_li]:min-w-0 [&_small]:text-slate-500 dark:[&_small]:text-slate-400">
                        {items.map(ticker => (
                            <li key={ticker.symbol}>
                                <Link href={localizedPath(`/stock/${ticker.symbol}`, lang)} prefetch={false}>
                                    <b>{ticker.symbol}</b> <small>{currentExchange(ticker.exchange)}</small> {tickerName(ticker, lang)}
                                </Link>
                            </li>
                        ))}
                    </ul>
                </section>
            ))}
        </div>
    );
}
