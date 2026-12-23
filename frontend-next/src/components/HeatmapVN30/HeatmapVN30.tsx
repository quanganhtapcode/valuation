'use client';

import { apiFetch } from '@/lib/api/fetch';

import { getChartTheme } from '@/lib/chartTheme';

import { useEffect, useRef, useState, useMemo } from 'react';
import { API_BASE, isTradingHours, PRICE_SYNC_INTERVAL_MS } from '@/lib/api';
import type { HeatmapData, HeatmapExchange } from '@/lib/heatmap/types';
import { useHnxPhase } from '@/lib/market/useHnxPhase';
import { heatmapRefreshDelay, heatmapRetryDelay } from '@/lib/heatmap/refresh';
import { heatmapSectorName } from '@/lib/heatmap/labels';
import { useLanguage } from '@/contexts/LanguageContext';
import { translations } from '@/lib/i18n/translations';
import { localizedPath } from '@/lib/i18n/localePath';
import { prefetchStockData } from '@/lib/stock/navigationData';

//  Types
interface TileRect { x: number; y: number; w: number; h: number }
interface TileItem<T> { item: T; rect: TileRect }

interface HeatmapVN30Props {
  initialData?: HeatmapData | null;
  initialFetchedAt?: number;
  externalData?: HeatmapData | null;
  useExternalOnly?: boolean;
}

interface HeatmapSnapshot {
  exchange: HeatmapExchange;
  data: HeatmapData;
  fetchedAt: number;
}

const HEATMAP_EXCHANGES: { value: HeatmapExchange; label: string }[] = [
  { value: 'HSX', label: 'HOSE' },
  { value: 'HNX', label: 'HNX' },
  { value: 'UPCOM', label: 'UPCOM' },
];

//  Squarify Treemap
function worstAspect(rowAreas: number[], longSide: number): number {
  if (!rowAreas.length || longSide === 0) return Infinity;
  const s = rowAreas.reduce((a, b) => a + b, 0);
  const rmax = Math.max(...rowAreas);
  const rmin = Math.min(...rowAreas);
  const l2 = longSide * longSide;
  const s2 = s * s;
  return Math.max((rmax * l2) / s2, s2 / (rmin * l2));
}

function squarifyTile<T>(
  items: T[],
  getValue: (d: T) => number,
  x0: number, y0: number, x1: number, y1: number,
): TileItem<T>[] {
  const filtered = items.filter(d => getValue(d) > 0);
  if (!filtered.length) return [];
  const sorted = [...filtered].sort((a, b) => getValue(b) - getValue(a));
  const totalValue = sorted.reduce((s, d) => s + getValue(d), 0);
  const totalArea = (x1 - x0) * (y1 - y0);
  const nodes = sorted.map(d => ({ item: d, area: (getValue(d) / totalValue) * totalArea }));
  const result: TileItem<T>[] = [];
  function place(ns: typeof nodes, rx0: number, ry0: number, rx1: number, ry1: number) {
    const rw = rx1 - rx0, rh = ry1 - ry0;
    if (!ns.length || rw <= 0 || rh <= 0) return;
    if (ns.length === 1) { result.push({ item: ns[0].item, rect: { x: rx0, y: ry0, w: rw, h: rh } }); return; }
    const horiz = rw >= rh;
    const longSide = horiz ? rw : rh;
    const row = [ns[0]]; let i = 1;
    while (i < ns.length) {
      const cand = [...row, ns[i]].map(n => n.area);
      if (worstAspect(cand, longSide) <= worstAspect(row.map(n => n.area), longSide)) { row.push(ns[i++]); } else break;
    }
    const rowArea = row.reduce((s, n) => s + n.area, 0);
    const stripThick = rowArea / longSide;
    let offset = horiz ? rx0 : ry0;
    for (const n of row) {
      const cellLen = (n.area / rowArea) * longSide;
      result.push({
        item: n.item, rect: horiz
          ? { x: offset, y: ry0, w: cellLen, h: stripThick }
          : { x: rx0, y: offset, w: stripThick, h: cellLen }
      });
      offset += cellLen;
    }
    const rem = ns.slice(row.length);
    if (rem.length) {
      if (horiz) place(rem, rx0, ry0 + stripThick, rx1, ry1);
      else place(rem, rx0 + stripThick, ry0, rx1, ry1);
    }
  }
  place(nodes, x0, y0, x1, y1);
  return result;
}

//  Color Scale
function changeColor(pct: number, isDark: boolean): string {
  if (pct === undefined || pct === null) return '#ffffff';
  if (isDark) {
    if (pct <= -5) return '#c43d58';
    if (pct <= -2) return '#aa4056';
    if (pct < 0) return '#873d50';
    if (pct === 0) return '#34435a';
    if (pct < 2) return '#16845f';
    if (pct < 5) return '#119b6c';
    return '#0cac75';
  }
  if (pct <= -5) return '#f4889a';
  if (pct <= -2) return '#f8a9b4';
  if (pct < 0) return '#fce0e3';
  if (pct === 0) return '#f3f4f6';
  if (pct < 2) return '#e0f3d8';
  if (pct < 5) return '#bceaa8';
  return '#8bd071';
}

function textColor(isDark: boolean): string {
  return isDark ? '#f8fafc' : '#0f172a';
}

function sectorTextColor(pct: number, isDark: boolean): string {
  if (pct > 0) return isDark ? '#86efac' : '#065f46';
  if (pct < 0) return isDark ? '#fda4af' : '#991b1b';
  return isDark ? '#94a3b8' : '#64748b';
}

const SECTOR_PAD = 4;
const STOCK_GAP = 1.5;
const LABEL_H = 20;

//  Component
export default function HeatmapVN30({ initialData = null, initialFetchedAt = 0, externalData = null, useExternalOnly = false }: HeatmapVN30Props) {
  const { lang } = useLanguage();
  const labels = translations[lang].dashboard;
  const [snapshot, setSnapshot] = useState<HeatmapSnapshot | null>(() => {
    const data = externalData ?? initialData;
    return data ? { exchange: 'HSX', data, fetchedAt: initialFetchedAt } : null;
  });
  const snapshotRef = useRef(snapshot);
  const [selectedExchange, setExchange] = useState<HeatmapExchange>('HSX');
  const hnxMerged = useHnxPhase() === 'merged';
  const exchange = hnxMerged && selectedExchange === 'HNX' ? 'HSX' : selectedExchange;
  const exchangeTabs = HEATMAP_EXCHANGES.filter(item => !hnxMerged || item.value !== 'HNX');
  const activeExchangeRef = useRef<HeatmapExchange>('HSX');
  const polledExchangeRef = useRef<HeatmapExchange>('HSX');
  const [cw, setCw] = useState(800);
  const [ch, setCh] = useState(600);
  const [isDark, setIsDark] = useState(false);
  const [hover, setHover] = useState<{
    ticker: string; change: number; price: number; cap: number;
    name: string; sector: string;
    mx: number; my: number;
  } | null>(null);
  const containerRef = useRef<HTMLDivElement>(null);

  // Never show the previous exchange beneath a newly selected exchange tab.
  const data = snapshot?.exchange === exchange ? snapshot.data : null;
  // Derive loading from data being null — polling updates never trigger a spinner flash
  const loading = data === null;

  // Responsive sizing
  useEffect(() => {
    const el = containerRef.current;
    if (!el) return;
    const updateSize = () => {
      const w = el.clientWidth || 800;
      setCw(w);
      setCh(w < 640 ? 450 : 600);
    };
    updateSize();
    const ro = new ResizeObserver(updateSize);
    ro.observe(el);
    return () => ro.disconnect();
  }, []);

  // Dark mode detection
  useEffect(() => {
    const check = () => setIsDark(document.documentElement.classList.contains('dark'));
    check();
    const obs = new MutationObserver(check);
    obs.observe(document.documentElement, { attributes: true, attributeFilter: ['class'] });
    return () => obs.disconnect();
  }, []);

  useEffect(() => {
    activeExchangeRef.current = exchange;
  }, [exchange]);

  useEffect(() => {
    if (!externalData) return;
    let disposed = false;
    queueMicrotask(() => {
      if (disposed) return;
      const next = { exchange: activeExchangeRef.current, data: externalData, fetchedAt: Date.now() };
      snapshotRef.current = next;
      setSnapshot(next);
    });
    return () => { disposed = true; };
  }, [externalData]);

  useEffect(() => {
    if (useExternalOnly) return;
    const controller = new AbortController();
    let timer: ReturnType<typeof setTimeout> | undefined;
    let running = false;
    let failures = 0;
    const switched = polledExchangeRef.current !== exchange;
    polledExchangeRef.current = exchange;
    const regularDelay = () => isTradingHours() ? PRICE_SYNC_INTERVAL_MS : 300000;
    const schedule = (delay: number) => {
      clearTimeout(timer);
      if (!controller.signal.aborted && document.visibilityState === 'visible') {
        timer = setTimeout(() => { void refresh(); }, delay);
      }
    };
    const refresh = async () => {
      if (running || controller.signal.aborted || document.visibilityState !== 'visible') return;
      running = true;
      let delay = regularDelay();
      try {
        const response = await apiFetch(`${API_BASE}/market/heatmap?exchange=${exchange}&limit=200`, {
          signal: AbortSignal.any([controller.signal, AbortSignal.timeout(10000)]),
        });
        if (!response.ok) throw new Error(`Heatmap request failed: ${response.status}`);
        const nextData: HeatmapData = await response.json();
        if (!Array.isArray(nextData?.sectors) || nextData.sectors.length === 0) {
          throw new Error('Heatmap data is unavailable');
        }
        if (controller.signal.aborted) return;
        const next = { exchange, data: nextData, fetchedAt: Date.now() };
        snapshotRef.current = next;
        setSnapshot(next);
        failures = 0;
      } catch {
        if (controller.signal.aborted) return;
        failures += 1;
        delay = heatmapRetryDelay(failures);
      } finally {
        running = false;
        schedule(delay);
      }
    };
    const onVisibility = () => {
      clearTimeout(timer);
      if (document.visibilityState === 'visible') void refresh();
    };
    const seeded = snapshotRef.current;
    const delay = !switched && seeded?.exchange === exchange
      ? heatmapRefreshDelay(seeded.fetchedAt, regularDelay())
      : 0;
    if (delay > 0) schedule(delay);
    else void refresh();
    document.addEventListener('visibilitychange', onVisibility);
    return () => {
      controller.abort();
      clearTimeout(timer);
      document.removeEventListener('visibilitychange', onVisibility);
    };
  }, [exchange, useExternalOnly]);

  const theme = getChartTheme(isDark);
  const svgBg = 'var(--chart-surface)';
  const labelBg = 'var(--chart-surface)';
  const labelText = 'var(--chart-muted)';

  const sectorTiles = useMemo(
    () => squarifyTile(data?.sectors ?? [], s => s.totalCap, 0, 0, cw, ch).map(({ item: sector, rect }) => {
      const sx = rect.x + SECTOR_PAD;
      const sy = rect.y + SECTOR_PAD;
      const sw = Math.max(0, rect.w - SECTOR_PAD * 2);
      const sh = Math.max(0, rect.h - SECTOR_PAD * 2);
      const hasLabel = sw >= 50 && sh >= LABEL_H + 4;
      return {
        sector, sx, sy, sw, sh, hasLabel,
        stockTiles: squarifyTile(sector.stocks, stock => stock.cap,
          sx, sy + (hasLabel ? LABEL_H : 0), sx + sw, sy + sh),
        topCapTickers: new Set([...sector.stocks].sort((a, b) => b.cap - a.cap).slice(0, 3).map(stock => stock.ticker)),
      };
    }),
    [data, cw, ch],
  );

  return (
    <div className="overflow-hidden rounded-xl border border-slate-200/80 bg-white/95 p-0.5 shadow-sm dark:border-slate-800 dark:bg-slate-900">
      {!useExternalOnly && (
        <div className="flex items-center justify-between gap-3 border-b border-slate-200 px-4 py-3 dark:border-slate-800">
          <h2 className="min-w-0 text-base font-semibold text-tremor-content-strong dark:text-dark-tremor-content-strong">{labels.heatmap}</h2>
          <div className="grid grid-flow-col auto-cols-fr rounded-md border border-slate-200 bg-slate-50 p-0.5 dark:border-slate-700 dark:bg-slate-900">
            {exchangeTabs.map(item => (
              <button
                key={item.value}
                type="button"
                onClick={() => { setHover(null); setExchange(item.value); }}
                className={`min-w-14 rounded px-2 py-1 text-xs font-semibold transition-colors ${
                  exchange === item.value
                    ? 'bg-white text-slate-900 shadow-sm dark:bg-slate-800 dark:text-slate-100'
                    : 'text-slate-500 hover:text-slate-900 dark:text-slate-400 dark:hover:text-slate-100'
                }`}
              >
                {item.label}
              </button>
            ))}
          </div>
        </div>
      )}

      <div ref={containerRef} className="relative w-full" style={{ height: ch }}>
        {loading ? (
          <div className="absolute inset-0 flex items-center justify-center">
            <div className="w-8 h-8 border-2 border-indigo-500 border-t-transparent rounded-full animate-spin" />
          </div>
        ) : (
          <svg
            data-testid="market-heatmap" role="img" aria-label={labels.heatmap}
            width="100%" height="100%" viewBox={`0 0 ${cw} ${ch}`} preserveAspectRatio="none"
            style={{
              display: 'block',
              fontFamily: 'var(--font-family-base)',
              userSelect: 'none'
            }}
            onMouseLeave={() => setHover(null)}
          >
            <rect x={0} y={0} width={cw} height={ch} fill={svgBg} />

            {sectorTiles.map(({ sector, sx, sy, sw, sh, hasLabel, stockTiles, topCapTickers }) => {
              if (sw < 4 || sh < 4) return null;

              const sign = sector.avgChange >= 0 ? '+' : '';
              const pct = `${sign}${sector.avgChange.toFixed(2)}%`;
              const sectorLabel = heatmapSectorName(sector.name, lang, sector.shortName);
              const maxLabelLength = Math.max(1, Math.floor((sw - 48) / 6));
              const visibleLabel = sectorLabel.length > maxLabelLength
                ? `${sectorLabel.slice(0, Math.max(0, maxLabelLength - 1))}…` : sectorLabel;

              return (
                <g key={sector.name}>
                  <rect x={sx} y={sy} width={sw} height={sh} fill={labelBg} rx={0} />

                  {hasLabel && (
                    <g transform={`translate(${sx}, ${sy})`} style={{ pointerEvents: 'none' }}>
                      <text x={0} y={15} fontSize={11} fontWeight="700" fill={labelText}>
                        {visibleLabel}
                        <tspan dx={6} fill={sectorTextColor(sector.avgChange, isDark)} fontSize={10} fontWeight="600">{pct}</tspan>
                      </text>
                    </g>
                  )}

                  {stockTiles.map(({ item: stock, rect: r }) => {
                    const ix = r.x + STOCK_GAP;
                    const iy = r.y + STOCK_GAP;
                    const iw = Math.max(0, r.w - STOCK_GAP * 2);
                    const ih = Math.max(0, r.h - STOCK_GAP * 2);
                    if (iw < 2 || ih < 2) return null;

                    const bg = changeColor(stock.change, isDark);
                    const fg = textColor(isDark);
                    const cx = ix + iw / 2;
                    const cy = iy + ih / 2;
                    const fs = Math.min(14, Math.max(8, Math.min(iw / 4.2, ih / 3.0)));
                    const showTicker = iw >= 18 && ih >= 12;
                    const isImportant = topCapTickers.has(stock.ticker) || Math.abs(stock.change) >= 5;
                    const showPct = isImportant && iw >= 32 && ih >= 30;

                    return (
                      <g
                        key={stock.ticker}
                        style={{ cursor: 'pointer' }}
                        onMouseEnter={() => prefetchStockData(stock.ticker)}
                        onClick={() => window.open(localizedPath(`/stock/${stock.ticker}`, lang), '_blank')}
                        onMouseMove={e => {
                          const svg = (e.currentTarget as SVGGElement).closest('svg');
                          const br = svg?.getBoundingClientRect();
                          if (!br) return;
                          setHover({
                            ticker: stock.ticker, change: stock.change, price: stock.price,
                            cap: stock.cap, name: stock.name ?? '', sector: stock.sector ?? '',
                            mx: (e.clientX - br.left) * cw / br.width,
                            my: (e.clientY - br.top) * ch / br.height,
                          });
                        }}
                      >
                        <rect x={ix} y={iy} width={iw} height={ih} fill={bg} rx={0} />
                        {showTicker && (
                          <text x={cx} y={cy - (showPct ? fs * 0.75 : 0)} fill={fg} fontSize={fs} fontWeight="800"
                            textAnchor="middle" dominantBaseline="middle" style={{ pointerEvents: 'none', letterSpacing: '-0.02em' }}>
                            {stock.ticker}
                          </text>
                        )}
                        {showPct && (
                          <text x={cx} y={cy + fs * 1.15} fill={fg} fontSize={Math.max(7, fs * 0.85)} fontWeight="600"
                            textAnchor="middle" dominantBaseline="middle" opacity={0.9} style={{ pointerEvents: 'none' }}>
                            {stock.change >= 0 ? '+' : ''}{stock.change.toFixed(2)}%
                          </text>
                        )}
                      </g>
                    );
                  })}

                  <rect x={sx} y={sy} width={sw} height={sh} fill="none"
                    stroke={isDark ? 'rgba(255,255,255,0.06)' : 'rgba(0,0,0,0.04)'} strokeWidth={1} rx={0}
                    style={{ pointerEvents: 'none' }} />
                </g>
              );
            })}

            {hover && (() => {
              const TW = 200; const TH = 80;
              let tx = hover.mx + 15; let ty = hover.my + 15;
              if (tx + TW > cw) tx = hover.mx - TW - 15;
              if (ty + TH > ch) ty = hover.my - TH - 15;
              if (tx < 5) tx = 5; if (ty < 5) ty = 5;
              const isUp = hover.change > 0; const isDown = hover.change < 0;
              const color = isUp ? (isDark ? '#86efac' : '#065f46') : (isDown ? (isDark ? '#fda4af' : '#991b1b') : '#64748b');
              const bgSubtle = isUp ? (isDark ? '#14532d' : '#f0fdf4') : (isDown ? (isDark ? '#881337' : '#fef2f2') : (isDark ? '#334155' : '#f8fafc'));
              const tBg = theme.tooltipBg;
              const tStroke = theme.tooltipBorder;
              return (
                <g style={{ pointerEvents: 'none' }}>
                  <rect x={tx} y={ty} width={TW} height={TH} fill={tBg} rx={8} stroke={tStroke} strokeWidth={1} filter="drop-shadow(0 4px 8px rgba(0,0,0,0.08))" />
                  <text x={tx + 12} y={ty + 20} fill={theme.tooltipMuted} fontSize={11} fontWeight="600">{heatmapSectorName(hover.sector, lang)}</text>
                  <text x={tx + 12} y={ty + 42} fill={isDark ? '#f8fafc' : '#0f172a'} fontSize={15} fontWeight="800">{hover.ticker}</text>
                  <text x={tx + 12} y={ty + 58} fill={isDark ? '#f1f5f9' : '#0f172a'} fontSize={13} fontWeight="700">
                    {hover.price > 0 ? hover.price.toLocaleString(translations[lang].overview.locale) : '--'}
                  </text>
                  <g transform={`translate(${tx + 105}, ${ty + 44})`}>
                    <rect x={0} y={0} width={80} height={18} rx={6} fill={bgSubtle} />
                    <text x={6} y={13} fill={color} fontSize={11} fontWeight="800">
                      {isUp ? '▲' : (isDown ? '▼' : '—')} {Math.abs(hover.change).toFixed(2)}%
                    </text>
                  </g>
                </g>
              );
            })()}
          </svg>
        )}
      </div>
    </div>
  );
}
