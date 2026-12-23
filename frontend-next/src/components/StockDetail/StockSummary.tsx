import StockLink from '@/components/StockLink';
import Link from 'next/link';
import { tickers } from '@/app/[lang]/stock/[symbol]/tickerCatalog';
import { localizedCopy } from '@/lib/i18n/copy';
import { localizedPath } from '@/lib/i18n/localePath';
import type { Lang } from '@/lib/i18n/translations';
import { sectorPeers, tickerName, tickerSector, type ListedTicker } from '@/lib/stock/list';
import type { StockSnapshot } from '@/lib/stock/snapshot.server';

/** Server-rendered figures and links; the live figures are in StockDetailClient. */
export default function StockSummary({ ticker, lang, snapshot }: { ticker: ListedTicker; lang: Lang; snapshot: StockSnapshot }) {
    const copy = localizedCopy[lang].components_StockSummary;
    const locale = lang === 'vi' ? 'vi-VN' : 'en-US';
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
    const peers = sectorPeers(tickers, ticker.symbol);

    return (
        <section className="mx-auto mt-6 max-w-[1600px] space-y-6 px-4 pb-6 text-sm text-slate-600 sm:px-6 dark:text-slate-300">
            {snapshot.fetchedAt !== null && (
                <div>
                    <h2 className="text-base font-semibold text-slate-900 dark:text-slate-50">{copy.title.replace('{symbol}', ticker.symbol)}</h2>
                    <dl className="mt-3 flex flex-wrap gap-x-8 gap-y-3">
                        {figures.map(([label, value]) => (
                            <div key={label}>
                                <dt className="text-xs text-slate-500 dark:text-slate-400">{label}</dt>
                                <dd className="font-medium tabular-nums text-slate-900 dark:text-slate-100">{value}</dd>
                            </div>
                        ))}
                    </dl>
                    <p className="mt-2 text-xs text-slate-500 dark:text-slate-400">
                        {copy.asOf.replace('{time}', new Date(snapshot.fetchedAt).toLocaleString(locale, { timeZone: 'Asia/Ho_Chi_Minh', dateStyle: 'short', timeStyle: 'short' }))}
                    </p>
                </div>
            )}
            <nav aria-label={copy.peers.replace('{sector}', tickerSector(ticker, lang))}>
                {peers.length > 0 && <>
                    <h2 className="text-base font-semibold text-slate-900 dark:text-slate-50">{copy.peers.replace('{sector}', tickerSector(ticker, lang))}</h2>
                    <ul className="mt-3 grid gap-x-6 gap-y-2 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">
                        {peers.map(peer => (
                            <li key={peer.symbol} className="min-w-0">
                                <StockLink symbol={peer.symbol} href={localizedPath(`/stock/${peer.symbol}`, lang)} className="block truncate hover:underline">
                                    <span className="font-semibold text-blue-700 dark:text-blue-400">{peer.symbol}</span> {tickerName(peer, lang)}
                                </StockLink>
                            </li>
                        ))}
                    </ul>
                </>}
                <Link href={localizedPath('/stocks', lang)} prefetch={false} className="mt-3 inline-block font-medium text-blue-700 hover:underline dark:text-blue-400">{copy.all}</Link>
            </nav>
        </section>
    );
}
