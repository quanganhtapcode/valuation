import StockLink from '@/components/StockLink';
import Link from 'next/link';
import styles from '@/app/[lang]/stock/[symbol]/page.module.css';
import { etfs, tickers } from '@/app/[lang]/stock/[symbol]/tickerCatalog';
import { localizedCopy } from '@/lib/i18n/copy';
import { locales, localizedPath } from '@/lib/i18n/localePath';
import type { Lang } from '@/lib/i18n/translations';
import { sectorPeers, shortName, tickerName, tickerSector, type ListedTicker } from '@/lib/stock/list';
import type { StockSnapshot } from '@/lib/stock/snapshot.server';

/** Server-rendered figures and links; the live figures are in StockDetailClient. */
export default function StockSummary({ ticker, lang, snapshot }: { ticker: ListedTicker; lang: Lang; snapshot: StockSnapshot }) {
    const copy = localizedCopy[lang].components_StockSummary;
    const locale = locales[lang];
    const number = (value: number, digits = 0) => value.toLocaleString(locale, { minimumFractionDigits: digits, maximumFractionDigits: digits });
    const percent = (value: number | null) => value === null ? null : `${number(value * 100, 1)}%`;
    const figures = [
        [copy.price, snapshot.price && `${number(snapshot.price)} ${copy.priceUnit}`],
        [copy.marketCap, snapshot.marketCap && `${number(snapshot.marketCap / 1e9)} ${copy.capUnit}`],
        ['P/E', snapshot.pe && number(snapshot.pe, 2)],
        ['P/B', snapshot.pb && number(snapshot.pb, 2)],
        ['ROE', percent(snapshot.roe)],
        ['ROA', percent(snapshot.roa)],
        [copy.margin, percent(snapshot.netMargin)],
    ].filter(([, value]) => value);
    const isEtf = ticker.sector === 'ETF';
    const peers = sectorPeers(isEtf ? etfs : tickers, ticker.symbol, isEtf ? etfs.length : undefined);

    const heading = 'text-base font-semibold text-slate-900 dark:text-slate-50';
    const peersTitle = isEtf ? copy.etfs : copy.peers.replace('{sector}', tickerSector(ticker, lang));

    return (
        <div className={`${styles.container} space-y-4 !pt-0`}>
            {snapshot.fetchedAt !== null && (
                <section className={styles.section}>
                    <div className="flex flex-wrap items-baseline justify-between gap-x-4 gap-y-1">
                        <h2 className={heading}>{copy.title.replace('{symbol}', ticker.symbol)}</h2>
                        <p className="text-xs text-slate-500 dark:text-slate-400">
                            {copy.asOf.replace('{time}', new Date(snapshot.fetchedAt).toLocaleString(locale, { timeZone: 'Asia/Ho_Chi_Minh', dateStyle: 'short', timeStyle: 'short' }))}
                        </p>
                    </div>
                    {/* The price spans two columns on small screens, so seven figures fill the grid. */}
                    <dl className="mt-4 grid grid-cols-2 gap-x-4 gap-y-4 sm:grid-cols-4 xl:grid-cols-8">
                        {figures.map(([label, value]) => (
                            <div key={label} className="min-w-0 first:col-span-2">
                                <dt className="text-xs text-slate-500 dark:text-slate-400">{label}</dt>
                                <dd className="mt-0.5 text-sm font-semibold tabular-nums text-slate-900 dark:text-slate-100">{value}</dd>
                            </div>
                        ))}
                    </dl>
                </section>
            )}
            <nav aria-label={peersTitle} className={styles.section}>
                <div className="flex flex-wrap items-baseline justify-between gap-x-4 gap-y-1">
                    <h2 className={heading}>{peersTitle}</h2>
                    <Link href={localizedPath('/stocks', lang)} prefetch={false} className="text-xs font-medium text-blue-700 hover:underline dark:text-blue-400">{copy.all}</Link>
                </div>
                {peers.length > 0 && (
                    <ul className="mt-4 grid grid-cols-2 gap-2 sm:grid-cols-3 lg:grid-cols-4 xl:grid-cols-6">
                        {peers.map(peer => (
                            <li key={peer.symbol} className="min-w-0">
                                <StockLink symbol={peer.symbol} href={localizedPath(`/stock/${peer.symbol}`, lang)} title={tickerName(peer, lang)}
                                    className="block rounded-lg border border-slate-200 px-3 py-2 transition-colors hover:border-blue-300 hover:bg-blue-50 dark:border-slate-700 dark:hover:border-blue-800 dark:hover:bg-blue-950/40">
                                    <span className="block text-sm font-semibold text-slate-900 dark:text-slate-100">{peer.symbol}</span>{' '}
                                    <span className="block truncate text-xs text-slate-500 dark:text-slate-400">{shortName(peer, lang)}</span>
                                </StockLink>
                            </li>
                        ))}
                    </ul>
                )}
            </nav>
        </div>
    );
}
