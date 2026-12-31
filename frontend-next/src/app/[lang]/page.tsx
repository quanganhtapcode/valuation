import { localizedCopy } from '@/lib/i18n/copy';
import MarketIndices from '@/components/HeroIndexCard/MarketIndices';
import { HeatmapVN30 } from '@/components/HeatmapVN30';
import { NewsPanel, MoversPanel, GoldPanel, PanelSkeleton, OverviewEarnings, OverviewForex, OverviewWatchlist, OverviewWidgets, OverviewPredictions } from './OverviewClient';
import styles from './page.module.css';
import { Suspense } from 'react';
import { getOverviewSnapshots } from '@/lib/market/snapshot.server';
import { createLocalizedMetadata, getRequestLang, type LocalizedPageProps } from '@/lib/i18n/routing';

// Live updates remain client-side; a bounded snapshot supplies the initial HTML.
export const revalidate = 900;

export const generateMetadata = ({ params }: LocalizedPageProps) => createLocalizedMetadata(params, '/', {
  vi: { title: 'Thị Trường Chứng Khoán Việt Nam Hôm Nay | VNINDEX, VN30', description: 'Theo dõi VNINDEX, VN30, top tăng giảm, heatmap, dòng tiền ngoại, tin tức và định giá cổ phiếu Việt Nam.' },
  en: { title: 'Vietnam Stock Market Today | VNINDEX, VN30 & Analysis', description: 'Track VNINDEX, VN30, top movers, market heatmap, foreign flows, news, and Vietnamese stock valuation.' },
  cn: { title: '越南股市今日行情 | VNINDEX、VN30 与分析', description: '跟踪 VNINDEX、VN30、涨跌榜、市场热力图、外资流向、新闻以及越南股票估值。' },
});

type Snapshots = ReturnType<typeof getOverviewSnapshots>;

async function MarketSection({ snapshot }: { snapshot: Snapshots['market'] }) {
  return <MarketIndices {...await snapshot} />;
}

async function HeatmapSection({ snapshot }: { snapshot: Snapshots['heatmap'] }) {
  return <HeatmapVN30 {...await snapshot} />;
}

async function NewsSection({ snapshot }: { snapshot: Snapshots['news'] }) {
  return <NewsPanel {...await snapshot} />;
}

async function MoversSection({ snapshot }: { snapshot: Snapshots['movers'] }) {
  return <MoversPanel {...await snapshot} />;
}

async function GoldSection({ snapshot }: { snapshot: Snapshots['gold'] }) {
  return <GoldPanel {...await snapshot} />;
}

export default async function OverviewPage({ params }: LocalizedPageProps) {
  const lang = await getRequestLang(params);
  const snapshots = getOverviewSnapshots();
  return (
    <div className={styles.container}>
      <div className={styles.mainContent}>
        <div className={styles.leftColumn}>
          <Suspense fallback={<PanelSkeleton height="h-[560px]" />}><MarketSection snapshot={snapshots.market} /></Suspense>
          <Suspense fallback={<PanelSkeleton height="h-[650px]" />}><HeatmapSection snapshot={snapshots.heatmap} /></Suspense>
          <OverviewEarnings />
          <div className="order-2">
            <Suspense fallback={<PanelSkeleton height="h-80" />}><NewsSection snapshot={snapshots.news} /></Suspense>
            <OverviewForex />
          </div>
        </div>
        <aside className={styles.rightColumn}>
          <OverviewWatchlist />
          <Suspense fallback={<PanelSkeleton height="h-64" />}><MoversSection snapshot={snapshots.movers} /></Suspense>
          <OverviewWidgets />
          <Suspense fallback={<PanelSkeleton />}><GoldSection snapshot={snapshots.gold} /></Suspense>
          <OverviewPredictions />
          <p className="px-1 text-[11px] leading-relaxed text-justify text-gray-400 dark:text-gray-500">
            {localizedCopy[lang].app_lang_page.disclaimer}
          </p>
        </aside>
      </div>
    </div>
  );
}
