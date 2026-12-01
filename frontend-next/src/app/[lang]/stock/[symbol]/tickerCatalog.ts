import tickerData from '../../../../../public/ticker_data.json';

export const tickers = tickerData.tickers;
const bySymbol = new Map<string, (typeof tickers)[number]>();
for (const ticker of tickers) {
  const key = ticker.symbol.toUpperCase();
  if (!bySymbol.has(key)) bySymbol.set(key, ticker);
}

export function findTicker(symbol: string) {
  return bySymbol.get(symbol.toUpperCase());
}
