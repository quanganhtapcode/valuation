import { tickerName, tickerSector } from '@/lib/stock/list';
import { currentExchange } from '@/lib/market/exchange';
import { findTicker } from './tickerCatalog';
import { getRequestLang } from '@/lib/i18n/routing';
import StockDetailClient from './StockDetailClient';
import { notFound } from 'next/navigation';
import StockSummary from '@/components/StockDetail/StockSummary';
import { getStockSnapshot } from '@/lib/stock/snapshot.server';

export default async function StockDetailPage({ params }: { params: Promise<{ lang: string; symbol: string }> }) {
    const { symbol: rawSymbol } = await params;
    const symbol = rawSymbol.toUpperCase();
    const lang = await getRequestLang(params);
    const ticker = findTicker(symbol);
    if (!ticker) notFound();
    // Bounded: a slow or failed backend leaves the browser to load these itself.
    const snapshot = await getStockSnapshot(symbol, lang);

    return (
        <StockDetailClient
            key={`${symbol}:${lang}`}
            isBank={ticker.sector === 'Ngân hàng'}
            isEtf={ticker.sector === 'ETF'}
            initialStockInfo={{
                symbol,
                companyName: tickerName(ticker, lang),
                sector: tickerSector(ticker, lang) || 'N/A',
                exchange: currentExchange(ticker.exchange) || 'N/A',
                overview: { description: snapshot.description },
            }}
        >
            <StockSummary ticker={ticker} lang={lang} snapshot={snapshot} />
        </StockDetailClient>
    );
}
