'use client';

import { isHomePath, isStockDetailPath } from '@/lib/i18n/localePath';

import dynamic from 'next/dynamic';
import { usePathname } from 'next/navigation';

const TickerTape = dynamic(() => import('./TickerTape'), {
  ssr: false,
});

export default function LazyTickerTape() {
  const pathname = usePathname();
  if (isStockDetailPath(pathname)) return null;
  // Phones show the strip on the home page only.
  return <div className={isHomePath(pathname) ? undefined : 'hidden md:block'}><TickerTape /></div>;
}
