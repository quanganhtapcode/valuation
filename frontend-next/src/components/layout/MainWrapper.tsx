'use client';

import { useEffect, useSyncExternalStore } from 'react';
import { isHomePath, isStockDetailPath } from '@/lib/i18n/localePath';
import { cancelStockNavigation, completeStockNavigation, getServerStockNavigation,
  getStockNavigation, subscribeStockNavigation } from '@/lib/stock/navigation';
import StockPageShell from '@/components/StockPageShell';
import { usePathname } from 'next/navigation';

export default function MainWrapper({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const pending = useSyncExternalStore(subscribeStockNavigation, getStockNavigation, getServerStockNavigation);
  const opening = pending !== null;
  const isStockPage = isStockDetailPath(pathname);
  // Navbar height, plus the 28px ticker strip: never on stock pages, home page only on phones.
  const paddingClass = isStockPage ? 'pt-[60px] md:pt-[68px]'
    : isHomePath(pathname) ? 'pt-[88px] md:pt-[96px]' : 'pt-[60px] md:pt-[96px]';

  useEffect(() => {
    if (!isStockPage) completeStockNavigation(pathname);
  }, [pathname, isStockPage]);
  useEffect(() => {
    window.addEventListener('popstate', cancelStockNavigation);
    return () => window.removeEventListener('popstate', cancelStockNavigation);
  }, []);

  return (
    <main aria-busy={Boolean(opening)} className={`${paddingClass} min-h-[calc(100vh-400px)]`}>
      {opening && <StockPageShell symbol={pending.symbol} lang={pending.lang} />}
      <div hidden={Boolean(opening)} style={opening ? undefined : { display: 'contents' }}>
        {children}
      </div>
    </main>
  );
}
