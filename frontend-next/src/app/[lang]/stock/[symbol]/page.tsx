import { currentExchange } from '@/lib/market/exchange';
import { findTicker } from './tickerCatalog';
import { getRequestLang } from '@/lib/i18n/routing';
import StockDetailClient from './StockDetailClient';
import { notFound } from 'next/navigation';

export default async function StockDetailPage({ params }: { params: Promise<{ lang: string; symbol: string }> }) {
    const { symbol: rawSymbol } = await params;
    const symbol = rawSymbol.toUpperCase();
    const lang = await getRequestLang(params);
    const ticker = findTicker(symbol);
    if (!ticker) notFound();
    // Fetch the optional profile independently in the browser so a cold upstream
    // cannot delay the quote shell or the first cached render.

    return (
        <StockDetailClient
            key={`${symbol}:${lang}`}
            initialStockInfo={{
                symbol,
                companyName: (lang === 'en' ? ticker.en_name : ticker.name) || ticker.name || symbol,
                sector: (lang === 'en' ? ticker.en_sector : ticker.sector) || ticker.sector || 'N/A',
                exchange: currentExchange(ticker.exchange) || 'N/A',
                overview: { description: '' },
            }}
        />
    );
}
