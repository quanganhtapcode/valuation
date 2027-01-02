import { languageAlternates } from '@/lib/i18n/localePath';
import { localizedCopy } from '@/lib/i18n/copy';
import { tickerName, tickerSector } from '@/lib/stock/list';
import { currentExchange } from '@/lib/market/exchange';
import type { Metadata } from 'next';
import { cache } from 'react';
import { notFound } from 'next/navigation';
import { siteConfig } from '@/config/siteConfig';
import { STOCK_PRERENDER_SYMBOLS } from '@/config/stockPrerender';
import { findTicker, tickers } from './tickerCatalog';
import { getRequestLang, localizedPath } from '@/lib/i18n/routing';
import type { Lang } from '@/lib/i18n/translations';

type Props = { params: Promise<{ lang: string; symbol: string }> };

// Build only a small set in every language. Other valid catalogue symbols are
// rendered on first request and cached with the same ISR policy.
export function generateStaticParams() {
  return tickers
    .filter(ticker => STOCK_PRERENDER_SYMBOLS.has(ticker.symbol))
    .map(ticker => ({ symbol: ticker.symbol }));
}
export const dynamic = 'force-static';
export const dynamicParams = true;
export const revalidate = 3600;

type StockSeoData = {
  symbol: string;
  companyName: string;
  sector: string;
  exchange: string;
};

function normalizeSymbol(symbol: string): string {
  return symbol.toUpperCase();
}

function buildDescription(data: StockSeoData, lang: Lang): string {
  if (data.sector === 'ETF') {
    return {
      vi: `Giá ${data.symbol} (${data.companyName}), niêm yết trên ${data.exchange}. Theo dõi giá, khối lượng, lịch sử giao dịch và chỉ báo kỹ thuật của quỹ ETF.`,
      en: `${data.symbol} (${data.companyName}) price, listed on ${data.exchange}. Follow this ETF's price, volume, trading history and technical indicators.`,
      cn: `${data.symbol}（${data.companyName}）价格，在 ${data.exchange} 上市。查看该 ETF 的价格、成交量、历史行情和技术指标。`,
    }[lang];
  }
  if (lang === 'en') {
    const identity = data.companyName && data.companyName !== data.symbol ? `${data.symbol} (${data.companyName})` : data.symbol;
    return `Analysis and valuation of ${identity}, listed on ${data.exchange}. Explore price history, financial statements, P/E, P/B, ROE, holders, news, and valuation models.`;
  }
  if (lang === 'cn') {
    const identity = data.companyName !== data.symbol ? `${data.symbol}（${data.companyName}）` : data.symbol;
    return `${identity}股票分析与估值，在 ${data.exchange} 上市。查看股价走势、财务报表、P/E、P/B、ROE、股东、新闻和估值模型。`;
  }
  const parts = [
    `Phân tích và định giá cổ phiếu ${data.symbol}`,
  ];

  if (data.companyName && data.companyName !== data.symbol) {
    parts.push(data.companyName);
  }

  if (data.exchange && data.exchange !== 'N/A') {
    parts.push(`niêm yết trên ${data.exchange}`);
  }

  if (data.sector && data.sector !== 'N/A' && data.sector.toLowerCase() !== 'unknown') {
    parts.push(`ngành ${data.sector}`);
  }

  return `${parts.join(', ')}. Theo dõi giá, lịch sử giao dịch, báo cáo tài chính, P/E, P/B, ROE, cổ đông, tin tức và mô hình định giá.`;
}

const getStockSeoData = cache((symbol: string, lang: Lang): StockSeoData | null => {
  const ticker = findTicker(symbol);
  if (!ticker) return null;

  const name = tickerName(ticker, lang).trim() || symbol;
  const sector = tickerSector(ticker, lang).trim() || 'N/A';
  const exchange = currentExchange(ticker.exchange) || 'N/A';

  return {
    symbol,
    companyName: name,
    sector,
    exchange,
  };
});

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  const { symbol } = await params;
  const lang = await getRequestLang(params);
  const sym = normalizeSymbol(symbol);

  const stock = getStockSeoData(sym, lang);
  if (!stock) notFound();

  const copy = localizedCopy[lang].app_lang_stock_layout;
  const isEtf = stock.sector === 'ETF';
  const heading = isEtf ? copy.etf : copy.valuation;
  const hasCompanyName = stock.companyName && stock.companyName !== sym;
  const pageTitle = hasCompanyName
    ? `${sym} - ${stock.companyName} | ${heading}`
    : `${sym} | ${heading}`;
  const description = buildDescription(stock, lang);
  const canonicalPath = localizedPath(`/stock/${sym}`, lang);
  const ogTitle = hasCompanyName
    ? `${sym} (${stock.companyName}) | ${isEtf ? copy.etf : copy.analysis} - Quang Anh`
    : `${sym} | ${copy.analysis} - Quang Anh`;

  const keywords = isEtf ? [sym, `${sym} ETF`, `${sym} price`, 'vietnam ETF'] : [
    `${sym} cổ phiếu`,
    `${sym} giá cổ phiếu`,
    `${sym} định giá`,
    `${sym} báo cáo tài chính`,
    `${sym} cổ đông`,
    `${sym} phân tích kỹ thuật`,
    `${sym} 股票`,
    `${sym} stock`,
    `${sym} valuation`,
    `${sym} price`,
    `${sym} financial statements`,
    `${sym} holders`,
    `${sym} Vietnam stock`,
    'vietnam stock analysis',
    'dcf valuation vietnam',
  ];

  if (hasCompanyName) {
    keywords.push(stock.companyName);
  }

  if (stock.sector && stock.sector !== 'N/A' && stock.sector.toLowerCase() !== 'unknown') {
    if (!isEtf) keywords.push(`${stock.sector} vietnam stocks`);
  }

  const ogImagePath = localizedPath(`/stock/${sym}/opengraph-image`, lang);

  return {
    title: pageTitle,
    description,
    keywords,
    alternates: {
      canonical: canonicalPath,
      languages: languageAlternates(`/stock/${sym}`),
    },
    openGraph: {
      title: ogTitle,
      description,
      url: canonicalPath,
      type: 'website',
      images: [
        {
          url: ogImagePath,
          width: 1200,
          height: 630,
          alt: `${sym} stock snapshot`,
        },
      ],
    },
    twitter: {
      card: 'summary_large_image',
      title: ogTitle,
      description,
      images: [ogImagePath],
    },
  };
}

export default async function StockLayout({
  children,
  params,
}: {
  children: React.ReactNode;
  params: Promise<{ lang: string; symbol: string }>;
}) {
  const { symbol } = await params;
  const sym = normalizeSymbol(symbol);
  const lang = await getRequestLang(params);

  const stock = getStockSeoData(sym, lang);
  if (!stock) notFound();
  const copy = localizedCopy[lang].app_lang_stock_layout;
  const companyName = stock.companyName || sym;
  const pageUrl = `${siteConfig.url}${localizedPath(`/stock/${sym}`, lang)}`;
  const displayName = companyName !== sym ? `${companyName} (${sym})` : sym;

  const webPageJsonLd = {
    '@context': 'https://schema.org',
    '@type': 'WebPage',
    name: `${displayName} - ${stock.sector === 'ETF' ? copy.etf : copy.analysis}`,
    description: buildDescription(stock, lang),
    url: pageUrl,
    inLanguage: lang === 'cn' ? 'zh-CN' : lang,
    isPartOf: {
      '@type': 'WebSite',
      name: siteConfig.name,
      url: siteConfig.url,
    },
    mainEntity: {
      '@type': stock.sector === 'ETF' ? 'InvestmentFund' : 'Corporation',
      name: companyName,
      tickerSymbol: sym,
      ...(stock.exchange && stock.exchange !== 'N/A' ? { stockExchange: stock.exchange } : {}),
      ...(stock.sector && stock.sector !== 'N/A' && stock.sector.toLowerCase() !== 'unknown'
        ? { knowsAbout: stock.sector }
        : {}),
    },
  };

  const breadcrumbJsonLd = {
    '@context': 'https://schema.org',
    '@type': 'BreadcrumbList',
    itemListElement: [
      {
        '@type': 'ListItem',
        position: 1,
        name: copy.home,
        item: `${siteConfig.url}/${lang}`,
      },
      {
        '@type': 'ListItem',
        position: 2,
        name: copy.stocks,
        item: `${siteConfig.url}${localizedPath('/stocks', lang)}`,
      },
      {
        '@type': 'ListItem',
        position: 3,
        name: sym,
        item: pageUrl,
      },
    ],
  };

  return (
    <>
      <script
        type="application/ld+json"
        dangerouslySetInnerHTML={{ __html: JSON.stringify(webPageJsonLd).replace(/</g, '\\u003c') }}
      />
      <script
        type="application/ld+json"
        dangerouslySetInnerHTML={{ __html: JSON.stringify(breadcrumbJsonLd).replace(/</g, '\\u003c') }}
      />
      {children}
    </>
  );
}
