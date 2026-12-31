'use client';


import { useEnglishNames } from '@/lib/stock/useEnglishNames';
import { sectorName } from '@/lib/stock/sectors';
import PageHeader from '@/components/layout/PageHeader';
import { DataTable } from '@/components/ui/DataTable';
import { localizedCopy } from '@/lib/i18n/copy';
import { useEffect, useMemo, useState } from 'react';
import StockLink from '@/components/StockLink';
import StockComparison from '@/components/Screener/StockComparison';
import Pagination from '@/components/ui/Pagination';
import SegmentedControl from '@/components/ui/SegmentedControl';
import {
  fetchScreener,
  fetchScreenerIcbSectors,
  HoseBoard,
  IcbSector,
  ScreenerFilters,
  ScreenerItem,
  ScreenerSortKey,
} from '@/lib/api';
import { useLanguage } from '@/contexts/LanguageContext';
import type { Lang } from '@/lib/i18n/translations';
import { translations } from '@/lib/i18n/translations';
import { localizedPath } from '@/lib/i18n/localePath';
import { currentExchange } from '@/lib/market/exchange';
import { useHnxPhase } from '@/lib/market/useHnxPhase';

const EXCHANGES = [['HSX', 'HOSE'], ['HNX', 'HNX'], ['UPCOM', 'UPCOM']] as const;

const PAGE_SIZE = 50;

const SORT_OPTIONS: Array<{ label: string; value: ScreenerSortKey }> = [
  { label: 'Market Cap', value: 'market_cap' },
  { label: 'Upside %',   value: 'upside_pct' },
  { label: 'P/E',        value: 'pe' },
  { label: 'P/B',        value: 'pb' },
  { label: 'ROE',        value: 'roe' },
  { label: 'Price',      value: 'price' },
  { label: 'Daily Chg',  value: 'daily_change' },
  { label: 'Rev Growth', value: 'revenue_growth' },
  { label: 'NP Growth',  value: 'net_profit_growth' },
];

const PE_RANGE             = { min: 0,    max: 60,      step: 1   };
const PB_RANGE             = { min: 0,    max: 10,      step: 0.1 };
const ROE_RANGE            = { min: -20,  max: 40,      step: 1   };
const PRICE_RANGE          = { min: 0,    max: 200000,  step: 1000 };
const MARKET_CAP_BN_RANGE  = { min: 0,    max: 1200000, step: 5000 };
const NET_MARGIN_RANGE     = { min: -30,  max: 50,      step: 1   };
const GROSS_MARGIN_RANGE   = { min: -10,  max: 80,      step: 1   };
const REVENUE_GROWTH_RANGE    = { min: -100, max: 300, step: 5 };
const NET_PROFIT_GROWTH_RANGE = { min: -100, max: 300, step: 5 };
const UPSIDE_PCT_RANGE     = { min: -100, max: 300,     step: 5   };

type SliderRange = { min: number; max: number };
type FilterTab = 'valuation' | 'quality' | 'growth';

function fmtNum(v: number | null | undefined, digits = 2) {
  if (v === null || v === undefined || !Number.isFinite(v)) return '-';
  return Number(v).toLocaleString('en-US', { maximumFractionDigits: digits });
}
function fmtPct(v: number | null | undefined) {
  if (v === null || v === undefined || !Number.isFinite(v)) return '-';
  return `${Number(v).toFixed(1)}%`;
}
function fmtMCap(v: number | null | undefined) {
  if (v == null || !Number.isFinite(v)) return '-';
  if (v >= 1e12) return `${(v / 1e12).toFixed(1)}T`;
  if (v >= 1e9)  return `${(v / 1e9).toFixed(0)}B`;
  if (v >= 1e6)  return `${(v / 1e6).toFixed(0)}M`;
  return fmtNum(v, 0);
}

function isActive(value: SliderRange, range: { min: number; max: number }) {
  return value.min > range.min || value.max < range.max;
}

function fmtSignedPct(v: number | null | undefined) {
  // Drop the decimal on very large moves so they fit a phone column.
  const text = v != null && Math.abs(v) >= 1000 ? `${v.toFixed(0)}%` : fmtPct(v);
  return v != null && v > 0 ? `+${text}` : text;
}
function changeColor(v: number | null | undefined) {
  if (!v) return 'text-slate-500 dark:text-slate-400';
  return v > 0 ? 'text-emerald-600 dark:text-emerald-400' : 'text-red-500 dark:text-red-400';
}
function upsideColor(v: number | null | undefined) {
  if (v == null) return '';
  if (v >= 20) return 'text-emerald-600 dark:text-emerald-400 font-semibold';
  if (v >= 0) return 'text-emerald-500 dark:text-emerald-500';
  return v >= -20 ? 'text-amber-600 dark:text-amber-400' : 'text-red-500 dark:text-red-400';
}

type RangePreset = { label: string; min: number; max: number };

function translatePreset(label: string, lang: Lang) {
  const copy = translations[lang].screenerPage;
  return ({ 'Tất cả': copy.all, 'Âm': copy.negative } as Record<string, string>)[label] ?? label;
}

function QuickRangeFilter({
  label, range, value, onChange, presets, valueFormatter,
}: {
  label: string;
  range: { min: number; max: number; step: number };
  value: SliderRange;
  onChange: (v: SliderRange) => void;
  presets: RangePreset[];
  valueFormatter?: (n: number) => string;
}) {
  const { lang } = useLanguage();
  const [advanced, setAdvanced] = useState(false);
  const format = valueFormatter ?? String;
  const selectedPreset = presets.find((preset) => preset.min === value.min && preset.max === value.max)?.label;
  const isCustom = !selectedPreset;
  const copy = translations[lang].screenerPage;

  return (
    <section className={`py-3 md:rounded-xl md:border md:p-3 ${isActive(value, range) ? 'md:border-indigo-300 md:bg-indigo-50/40 md:dark:border-indigo-800 md:dark:bg-indigo-950/20' : 'md:border-slate-200 md:bg-slate-50/60 md:dark:border-slate-800 md:dark:bg-slate-900/50'}`}>
      <div className="flex items-center justify-between gap-2">
        <h3 className="text-sm font-semibold text-slate-800 dark:text-slate-100">{label}</h3>
        {isActive(value, range) && <span className="rounded bg-indigo-100 px-1.5 py-0.5 text-[10px] font-semibold text-indigo-700 dark:bg-indigo-950/60 dark:text-indigo-300">{selectedPreset ? translatePreset(selectedPreset, lang) : copy.custom}</span>}
      </div>
      <div className="mt-2 flex gap-1.5 md:flex-wrap">
        {presets.map((preset) => {
          const active = preset.min === value.min && preset.max === value.max;
          return <button key={preset.label} type="button" onClick={() => onChange({ min: preset.min, max: preset.max })} className={`h-9 flex-auto whitespace-nowrap rounded-lg px-1.5 text-xs font-medium transition-colors md:h-auto md:flex-none md:px-2 md:py-1 md:text-[11px] ${active ? 'bg-indigo-600 text-white' : 'bg-white text-slate-600 ring-1 ring-slate-200 hover:border-indigo-300 hover:text-indigo-700 dark:bg-slate-800 dark:text-slate-300 dark:ring-slate-700'}`}>{translatePreset(preset.label, lang)}</button>;
        })}
        <button type="button" onClick={() => setAdvanced((open) => !open)} className={`h-9 flex-auto whitespace-nowrap rounded-lg px-1.5 text-xs font-medium transition-colors md:h-auto md:flex-none md:px-2 md:py-1 md:text-[11px] ${advanced || isCustom ? 'bg-slate-200 text-slate-800 dark:bg-slate-700 dark:text-slate-100' : 'text-slate-500 hover:text-slate-800 dark:text-slate-400 dark:hover:text-slate-100'}`}>{copy.custom}</button>
      </div>
      {advanced && (
        <div className="mt-3 grid grid-cols-2 gap-2 border-t border-slate-200 pt-3 dark:border-slate-700">
          {(['min', 'max'] as const).map((side) => <label key={side} className="text-[10px] font-medium uppercase tracking-wide text-slate-400">{side === 'min' ? copy.from : copy.to}
            <input type="number" min={range.min} max={range.max} step={range.step} value={value[side]} onChange={(event) => {
              const next = Number(event.target.value);
              onChange(side === 'min' ? { min: Math.min(next, value.max), max: value.max } : { min: value.min, max: Math.max(next, value.min) });
            }} className="mt-1 w-full rounded-lg border border-slate-200 bg-white px-2 py-1.5 text-xs font-medium tabular-nums text-slate-700 outline-none focus:border-indigo-500 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200" />
          </label>)}
          <p className="col-span-2 text-[10px] text-slate-400">{copy.filtering}: {format(value.min)} – {format(value.max)}</p>
        </div>
      )}
    </section>
  );
}

export default function ScreenerPage() {
  const { lang } = useLanguage();
  const englishNames = useEnglishNames(lang);
  const t = translations[lang].screenerPage;
  const [items, setItems]                     = useState<ScreenerItem[]>([]);
  const [total, setTotal]                     = useState(0);
  const [page, setPage]                       = useState(1);
  const [loading, setLoading]                 = useState(false);
  const [error, setError]                     = useState<string | null>(null);
  const [hasValuationData, setHasValuationData] = useState(false);
  const [activeTab, setActiveTab]             = useState<FilterTab>('valuation');
  const [filtersOpen, setFiltersOpen]         = useState(false);
  const [exchanges, setExchanges]             = useState<Set<string>>(new Set(['HSX', 'HNX', 'UPCOM']));
  // A board only exists on HOSE, so choosing one overrides the exchange pills.
  const [board, setBoard]                     = useState<HoseBoard | ''>('');
  const hnxPhase = useHnxPhase();
  const hnxMerged = hnxPhase === 'merged';
  const exchangeOptions = EXCHANGES.filter(([value]) => !hnxMerged || value !== 'HNX');
  const exchangeFilter = useMemo(() => {
    const options = EXCHANGES.map(([value]) => value).filter(value => !hnxMerged || value !== 'HNX');
    const active = options.filter(value => exchanges.has(value));
    return active.length && active.length < options.length ? active.join(',') : undefined;
  }, [exchanges, hnxMerged]);
  const [sortBy, setSortBy]                   = useState<ScreenerSortKey>('market_cap');
  const [sortOrder, setSortOrder]             = useState<'asc' | 'desc'>('desc');
  const [selectedSector, setSelectedSector]   = useState('');
  const [icbSectors, setIcbSectors]           = useState<IcbSector[]>([]);
  const [sectorOpen, setSectorOpen]           = useState(false);
  const [sectorQuery, setSectorQuery]         = useState('');

  // Valuation tab
  const [peRange, setPeRange]         = useState<SliderRange>({ min: PE_RANGE.min,            max: PE_RANGE.max            });
  const [pbRange, setPbRange]         = useState<SliderRange>({ min: PB_RANGE.min,            max: PB_RANGE.max            });
  const [priceRange, setPriceRange]   = useState<SliderRange>({ min: PRICE_RANGE.min,         max: PRICE_RANGE.max         });
  const [mcapRange, setMcapRange]     = useState<SliderRange>({ min: MARKET_CAP_BN_RANGE.min, max: MARKET_CAP_BN_RANGE.max });
  const [upsideRange, setUpsideRange] = useState<SliderRange>({ min: UPSIDE_PCT_RANGE.min,    max: UPSIDE_PCT_RANGE.max    });
  // Quality tab
  const [roeRange, setRoeRange]             = useState<SliderRange>({ min: ROE_RANGE.min,         max: ROE_RANGE.max         });
  const [netMarginRange, setNetMarginRange] = useState<SliderRange>({ min: NET_MARGIN_RANGE.min,  max: NET_MARGIN_RANGE.max  });
  const [grossMarginRange, setGrossMarginRange] = useState<SliderRange>({ min: GROSS_MARGIN_RANGE.min, max: GROSS_MARGIN_RANGE.max });
  // Growth tab
  const [revGrowthRange, setRevGrowthRange]   = useState<SliderRange>({ min: REVENUE_GROWTH_RANGE.min,    max: REVENUE_GROWTH_RANGE.max    });
  const [npGrowthRange, setNpGrowthRange]     = useState<SliderRange>({ min: NET_PROFIT_GROWTH_RANGE.min, max: NET_PROFIT_GROWTH_RANGE.max });

  const [debouncedFilters, setDebouncedFilters] = useState<ScreenerFilters>({});
  const totalPages = Math.max(1, Math.ceil(total / PAGE_SIZE));

  const sectorGroups = useMemo(() => {
    const query = sectorQuery.trim().toLocaleLowerCase('vi-VN');
    const groups: Record<string, IcbSector[]> = {};
    for (const sector of icbSectors) {
      const matches = !query || `${sector.icb_name1} ${sector.icb_name2} ${sectorName(sector.icb_name1, lang)} ${sectorName(sector.icb_name2, lang)}`.toLocaleLowerCase('vi-VN').includes(query);
      if (!matches) continue;
      const group = sector.icb_name1 || 'Khác';
      if (!groups[group]) groups[group] = [];
      groups[group].push(sector);
    }
    return Object.entries(groups);
  }, [icbSectors, lang, sectorQuery]);

  const liveFilters = useMemo<ScreenerFilters>(() => ({
    pe_min:               peRange.min > PE_RANGE.min             ? peRange.min             : undefined,
    pe_max:               peRange.max < PE_RANGE.max             ? peRange.max             : undefined,
    pb_min:               pbRange.min > PB_RANGE.min             ? pbRange.min             : undefined,
    pb_max:               pbRange.max < PB_RANGE.max             ? pbRange.max             : undefined,
    price_min:            priceRange.min > PRICE_RANGE.min       ? priceRange.min          : undefined,
    price_max:            priceRange.max < PRICE_RANGE.max       ? priceRange.max          : undefined,
    market_cap_min:       mcapRange.min > MARKET_CAP_BN_RANGE.min ? mcapRange.min * 1e9    : undefined,
    market_cap_max:       mcapRange.max < MARKET_CAP_BN_RANGE.max ? mcapRange.max * 1e9    : undefined,
    upside_pct_min:       upsideRange.min > UPSIDE_PCT_RANGE.min ? upsideRange.min         : undefined,
    upside_pct_max:       upsideRange.max < UPSIDE_PCT_RANGE.max ? upsideRange.max         : undefined,
    exchange:             board ? undefined : exchangeFilter,
    board:                board || undefined,
    sector:               selectedSector || undefined,
    roe_min:              roeRange.min > ROE_RANGE.min           ? roeRange.min            : undefined,
    roe_max:              roeRange.max < ROE_RANGE.max           ? roeRange.max            : undefined,
    net_margin_min:       netMarginRange.min > NET_MARGIN_RANGE.min   ? netMarginRange.min   : undefined,
    net_margin_max:       netMarginRange.max < NET_MARGIN_RANGE.max   ? netMarginRange.max   : undefined,
    gross_margin_min:     grossMarginRange.min > GROSS_MARGIN_RANGE.min ? grossMarginRange.min : undefined,
    gross_margin_max:     grossMarginRange.max < GROSS_MARGIN_RANGE.max ? grossMarginRange.max : undefined,
    revenue_growth_min:   revGrowthRange.min > REVENUE_GROWTH_RANGE.min    ? revGrowthRange.min    : undefined,
    revenue_growth_max:   revGrowthRange.max < REVENUE_GROWTH_RANGE.max    ? revGrowthRange.max    : undefined,
    net_profit_growth_min: npGrowthRange.min > NET_PROFIT_GROWTH_RANGE.min ? npGrowthRange.min     : undefined,
    net_profit_growth_max: npGrowthRange.max < NET_PROFIT_GROWTH_RANGE.max ? npGrowthRange.max     : undefined,
  }), [peRange, pbRange, priceRange, mcapRange, upsideRange, roeRange, netMarginRange, grossMarginRange, revGrowthRange, npGrowthRange, exchangeFilter, board, selectedSector]);

  const [selectedSymbols, setSelectedSymbols] = useState<string[]>([]);
  const [receivedAt, setReceivedAt] = useState('');
  const toggleComparison = (symbol: string) => setSelectedSymbols(previous => previous.includes(symbol) ? previous.filter(value => value !== symbol) : previous.length < 5 ? [...previous, symbol] : previous);

  // Per-tab active counts for badges
  const tabCounts = useMemo(() => ({
    valuation: [
      peRange, pbRange, priceRange, mcapRange,
      ...(hasValuationData ? [upsideRange] : []),
    ].filter((r, i) => {
      const ranges = [PE_RANGE, PB_RANGE, PRICE_RANGE, MARKET_CAP_BN_RANGE, UPSIDE_PCT_RANGE];
      return isActive(r, ranges[i]);
    }).length,
    quality: [roeRange, netMarginRange, grossMarginRange].filter((r, i) =>
      isActive(r, [ROE_RANGE, NET_MARGIN_RANGE, GROSS_MARGIN_RANGE][i])
    ).length,
    growth: [revGrowthRange, npGrowthRange].filter((r, i) =>
      isActive(r, [REVENUE_GROWTH_RANGE, NET_PROFIT_GROWTH_RANGE][i])
    ).length,
  }), [peRange, pbRange, priceRange, mcapRange, upsideRange, roeRange, netMarginRange, grossMarginRange, revGrowthRange, npGrowthRange, hasValuationData]);

  const totalActiveFilters = tabCounts.valuation + tabCounts.quality + tabCounts.growth + (selectedSector ? 1 : 0) + (board ? 1 : 0);

  // Load ICB sectors from VCI company DB
  useEffect(() => {
    fetchScreenerIcbSectors()
      .then(setIcbSectors)
      .catch(() => {/* ignore */});
  }, []);

  useEffect(() => {
    const t = setTimeout(() => { setPage(1); setDebouncedFilters(liveFilters); }, 180);
    return () => clearTimeout(t);
  }, [liveFilters]);

  useEffect(() => {
    let active = true;
    const loadData = async () => {
      setLoading(true);
      setError(null);
      try {
        const resp = await fetchScreener({ page, pageSize: PAGE_SIZE, sortBy, sortOrder, filters: debouncedFilters });
        // Ignore a slower response from a previous page, filter, or sort order.
        if (!active) return;
        if (!resp.success) throw new Error(t.loadFailed);
        setItems(resp.items || []);
        setTotal(resp.total || 0);
        setHasValuationData(!!resp.hasValuationData);
        setReceivedAt(new Date().toLocaleString(localizedCopy[lang].app_lang_screener_page.enGB));
      } catch (error) {
        if (active) setError(error instanceof Error ? error.message : t.loadFailed);
      } finally {
        if (active) setLoading(false);
      }
    };
    void loadData();
    return () => { active = false; };
  }, [debouncedFilters, page, sortBy, sortOrder, t.loadFailed, lang]);

  const toggleExchange = (ex: string) => {
    if (board) {
      // Leave the board view; the clicked exchange is always shown.
      setBoard('');
      setExchanges((prev) => new Set([...prev, 'HSX', ex]));
      setPage(1);
      return;
    }
    setExchanges((prev) => {
      const next = new Set(prev);
      if (hnxMerged) next.delete('HNX');
      if (next.has(ex) && next.size > 1) next.delete(ex);
      else next.add(ex);
      return next;
    });
    setPage(1);
  };

  const resetAll = () => {
    setExchanges(new Set(['HSX', 'HNX', 'UPCOM']));
    setBoard('');
    setSelectedSector('');
    setPeRange({ min: PE_RANGE.min, max: PE_RANGE.max });
    setPbRange({ min: PB_RANGE.min, max: PB_RANGE.max });
    setPriceRange({ min: PRICE_RANGE.min, max: PRICE_RANGE.max });
    setMcapRange({ min: MARKET_CAP_BN_RANGE.min, max: MARKET_CAP_BN_RANGE.max });
    setUpsideRange({ min: UPSIDE_PCT_RANGE.min, max: UPSIDE_PCT_RANGE.max });
    setRoeRange({ min: ROE_RANGE.min, max: ROE_RANGE.max });
    setNetMarginRange({ min: NET_MARGIN_RANGE.min, max: NET_MARGIN_RANGE.max });
    setGrossMarginRange({ min: GROSS_MARGIN_RANGE.min, max: GROSS_MARGIN_RANGE.max });
    setRevGrowthRange({ min: REVENUE_GROWTH_RANGE.min, max: REVENUE_GROWTH_RANGE.max });
    setNpGrowthRange({ min: NET_PROFIT_GROWTH_RANGE.min, max: NET_PROFIT_GROWTH_RANGE.max });
    setPage(1);
    setDebouncedFilters({});
  };

  const summary = useMemo(() => {
    if (loading) return t.loading;
    if (error) return error;
    return t.stocks(total);
  }, [loading, error, total, t]);

  const TABS: Array<{ id: FilterTab; label: string }> = [
    { id: 'valuation', label: t.valuation },
    { id: 'quality',   label: t.quality },
    { id: 'growth',    label: t.growth },
  ];

  const exchangeLabel = (row: ScreenerItem) => {
    const code = currentExchange(row.exchange ?? undefined, hnxPhase);
    return `${code === 'HSX' ? 'HOSE' : code || '—'}${row.board === 'PRIME' ? ' Prime' : ''}`;
  };

  // Phones show four figures per stock, following the selected tab.
  const phoneMetrics = (row: ScreenerItem): Array<[label: string, value: string, color?: string]> => {
    const copy = localizedCopy[lang].app_lang_screener_page;
    const marketCap: [string, string] = [t.marketCapShort, fmtMCap(row.marketCap)];
    if (activeTab === 'quality') return [['ROE', fmtPct(row.ttmRoe)], [t.netMarginShort, fmtPct(row.netMargin)], [t.grossMarginShort, fmtPct(row.grossMargin)], marketCap];
    if (activeTab === 'growth') return [[copy.revenueYoY, fmtSignedPct(row.revenueGrowthYoy), changeColor(row.revenueGrowthYoy)], [copy.profitYoY, fmtSignedPct(row.npatmiGrowthYoyQm1), changeColor(row.npatmiGrowthYoyQm1)], ['P/E', fmtNum(row.ttmPe, 1)], marketCap];
    return [marketCap, ['P/E', fmtNum(row.ttmPe, 1)], ['P/B', fmtNum(row.ttmPb, 1)],
      hasValuationData ? [t.upsideShort, fmtSignedPct(row.upsidePct), upsideColor(row.upsidePct)] : ['ROE', fmtPct(row.ttmRoe)]];
  };

  return (
    <div className="min-h-screen text-slate-900 dark:text-slate-100">
      <div className="page-shell space-y-4">

        {/* Header */}
        <PageHeader title={t.title} accent={t.titleAccent} color="indigo" subtitle={t.subtitle} actions={(
          <div className="flex w-full items-center justify-between gap-2 sm:w-auto sm:shrink-0 sm:justify-end">
            {/* Exchange pills — always visible */}
            <div className="flex gap-1">
              {exchangeOptions.map(([value, label]) => {
                const on = board ? value === 'HSX' : exchanges.has(value);
                return (
                  <button
                    key={value}
                    onClick={() => toggleExchange(value)}
                    aria-pressed={on}
                    className={`h-10 rounded-lg border px-3 text-sm font-semibold transition-colors ${
                      on
                        ? 'border-indigo-600 bg-indigo-50 text-indigo-700 dark:bg-indigo-950/40 dark:text-indigo-300'
                        : 'border-slate-200 bg-white text-slate-400 dark:border-slate-700 dark:bg-slate-900'
                    }`}
                  >
                    {label}
                  </button>
                );
              })}
            </div>

            {/* Mobile filter toggle */}
            <button
              onClick={() => setFiltersOpen((o) => !o)}
              className="flex h-10 items-center gap-2 rounded-lg border border-slate-200 bg-white px-3 text-sm font-medium md:hidden dark:border-slate-700 dark:bg-slate-900"
            >
              <svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
                <path strokeLinecap="round" strokeLinejoin="round" d="M3 4h18M7 12h10M11 20h2" />
              </svg>
              {t.filters}
              {totalActiveFilters > 0 && (
                <span className="rounded-full bg-indigo-600 text-white text-xs px-1.5 py-0.5 leading-none">{totalActiveFilters}</span>
              )}
            </button>
          </div>
        )} />

        <StockComparison symbols={selectedSymbols} lang={lang} onRemove={toggleComparison} />
        {/* Filter panel */}
        <div className={`rounded-xl border border-slate-200 bg-white dark:border-slate-800 dark:bg-slate-900 ${filtersOpen ? 'block' : 'hidden md:block'}`}>
          {/* Industry filter — the dataset exposes ICB levels 1 and 2; filtering uses level 2. */}
          <div className="relative z-10 flex flex-col gap-3 border-b border-slate-200 px-3 py-3 md:flex-row md:items-center md:justify-between md:px-4 dark:border-slate-800">
          {icbSectors.length > 0 && (
          <div className="flex min-w-0 flex-1 items-center gap-3">
              <span className="shrink-0 text-sm font-semibold text-slate-800 dark:text-slate-100">{t.industry}</span>
              <div className="relative min-w-0 flex-1 md:max-w-[330px]">
                <button
                  type="button"
                  onClick={() => setSectorOpen((open) => !open)}
                  className="flex w-full items-center justify-between rounded-lg border border-slate-200 bg-white px-3 py-2 text-left text-sm font-medium text-slate-700 transition-colors hover:border-indigo-400 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-200"
                  aria-expanded={sectorOpen}
                >
                  <span className="truncate">{selectedSector || t.allIndustries}</span>
                  <span className="ml-3 text-slate-400">⌄</span>
                </button>
                {sectorOpen && (
                  <div className="absolute right-0 top-[calc(100%+8px)] w-full overflow-hidden rounded-xl border border-slate-200 bg-white shadow-xl dark:border-slate-700 dark:bg-slate-900">
                    <div className="border-b border-slate-100 p-2 dark:border-slate-800">
                      <input
                        autoFocus
                        value={sectorQuery}
                        onChange={(event) => setSectorQuery(event.target.value)}
                        placeholder={t.searchIndustry}
                        className="w-full rounded-lg bg-slate-50 px-3 py-2 text-sm text-slate-800 outline-none placeholder:text-slate-400 focus:ring-2 focus:ring-indigo-500 dark:bg-slate-800 dark:text-slate-100"
                      />
                    </div>
                    <div className="max-h-72 overflow-y-auto p-1.5">
                      <button type="button" onClick={() => { setSelectedSector(''); setSectorOpen(false); setSectorQuery(''); setPage(1); }} className="flex w-full items-center rounded-lg px-2.5 py-2 text-left text-sm font-medium text-slate-700 hover:bg-indigo-50 hover:text-indigo-700 dark:text-slate-200 dark:hover:bg-indigo-950/40 dark:hover:text-indigo-300">{t.allIndustries}</button>
                      {sectorGroups.map(([group, sectors]) => (
                        <div key={group} className="py-1">
                          <p className="px-2.5 pb-1 pt-2 text-[10px] font-bold uppercase tracking-wider text-slate-400">{sectorName(group, lang)}</p>
                          {sectors.map((sector) => (
                            <button key={sector.icb_code2} type="button" onClick={() => { setSelectedSector(sector.icb_name2); setSectorOpen(false); setSectorQuery(''); setPage(1); }} className={`flex w-full items-center justify-between rounded-lg px-2.5 py-2 text-left text-sm transition-colors ${selectedSector === sector.icb_name2 ? 'bg-indigo-50 font-semibold text-indigo-700 dark:bg-indigo-950/40 dark:text-indigo-300' : 'text-slate-700 hover:bg-slate-50 dark:text-slate-200 dark:hover:bg-slate-800'}`}>
                              <span>{sectorName(sector.icb_name2, lang)}</span><span className="text-[10px] text-slate-400">ICB 2</span>
                            </button>
                          ))}
                        </div>
                      ))}
                      {sectorGroups.length === 0 && <p className="px-3 py-5 text-center text-sm text-slate-400">{t.noIndustries}</p>}
                    </div>
                  </div>
                )}
              </div>
              {selectedSector && <button type="button" onClick={() => { setSelectedSector(''); setPage(1); }} className="shrink-0 text-xs font-medium text-slate-400 hover:text-rose-500 dark:hover:text-rose-400">{t.clearIndustry}</button>}
            </div>
          )}
            <div className="flex items-center gap-3">
              <span className="shrink-0 text-sm font-semibold text-slate-800 dark:text-slate-100">{t.hoseBoard}</span>
              <SegmentedControl
                ariaLabel={t.hoseBoard}
                value={board}
                onChange={(value) => { setBoard(value); setPage(1); }}
                options={[{ id: '', label: t.all }, { id: 'PRIME', label: 'Prime' }, { id: 'STANDARD', label: 'Standard' }]}
              />
            </div>
          </div>

          {/* Tab bar */}
          <div className="flex border-b border-slate-200 dark:border-slate-800">
            {TABS.map(({ id, label }) => {
              const count = tabCounts[id];
              const active = activeTab === id;
              return (
                <button
                  key={id}
                  onClick={() => setActiveTab(id)}
                  className={`flex items-center gap-1.5 px-4 py-3 text-sm font-medium border-b-2 transition-colors ${
                    active
                      ? 'border-indigo-600 text-indigo-600 dark:text-indigo-400 dark:border-indigo-400'
                      : 'border-transparent text-slate-500 dark:text-slate-400 hover:text-slate-700 dark:hover:text-slate-200'
                  }`}
                >
                  {label}
                  {count > 0 && (
                    <span className={`rounded-full text-xs px-1.5 py-0.5 leading-none ${active ? 'bg-indigo-600 text-white' : 'bg-slate-200 dark:bg-slate-700 text-slate-600 dark:text-slate-300'}`}>
                      {count}
                    </span>
                  )}
                </button>
              );
            })}
            {totalActiveFilters > 0 && (
              <button
                onClick={resetAll}
                className="ml-auto mr-3 my-2 text-xs text-slate-400 hover:text-red-500 dark:hover:text-red-400 transition-colors self-center"
              >
                {t.clearFilters}
              </button>
            )}
          </div>

          {/* Tab content */}
          <div className="px-3 md:p-4">
            {activeTab === 'valuation' && (
              <div className="grid max-md:divide-y max-md:divide-slate-100 max-md:dark:divide-slate-800 md:grid-cols-3 lg:grid-cols-5 md:gap-3">
                <QuickRangeFilter label="P/E" range={PE_RANGE} value={peRange} onChange={setPeRange} presets={[{ label: 'Tất cả', ...PE_RANGE }, { label: '< 10', min: 0, max: 10 }, { label: '10–20', min: 10, max: 20 }, { label: '> 20', min: 20, max: 60 }]} />
                <QuickRangeFilter label="P/B" range={PB_RANGE} value={pbRange} onChange={setPbRange} valueFormatter={(n) => n.toFixed(1)} presets={[{ label: 'Tất cả', ...PB_RANGE }, { label: '< 1', min: 0, max: 1 }, { label: '1–3', min: 1, max: 3 }, { label: '> 3', min: 3, max: 10 }]} />
                <QuickRangeFilter label={t.price} range={PRICE_RANGE} value={priceRange} onChange={setPriceRange} valueFormatter={(n) => n >= 1000 ? `${(n / 1000).toFixed(0)}k` : String(n)} presets={[{ label: 'Tất cả', ...PRICE_RANGE }, { label: '< 20k', min: 0, max: 20000 }, { label: '20–50k', min: 20000, max: 50000 }, { label: '> 50k', min: 50000, max: 200000 }]} />
                <QuickRangeFilter label={t.marketCap} range={MARKET_CAP_BN_RANGE} value={mcapRange} onChange={setMcapRange} valueFormatter={(n) => n >= 1000 ? `${(n / 1000).toFixed(0)} ${translations[lang].units.trillionVnd}` : `${n} ${translations[lang].units.billionVnd}`} presets={[{ label: 'Tất cả', ...MARKET_CAP_BN_RANGE }, { label: '< 10k', min: 0, max: 10000 }, { label: '10–100k', min: 10000, max: 100000 }, { label: '> 100k', min: 100000, max: 1200000 }]} />
                {hasValuationData && <QuickRangeFilter label={t.upside} range={UPSIDE_PCT_RANGE} value={upsideRange} onChange={setUpsideRange} valueFormatter={(n) => `${n > 0 ? '+' : ''}${n}%`} presets={[{ label: 'Tất cả', ...UPSIDE_PCT_RANGE }, { label: 'Âm', min: -100, max: 0 }, { label: '0–20%', min: 0, max: 20 }, { label: '> 20%', min: 20, max: 300 }]} />}
              </div>
            )}
            {activeTab === 'quality' && (
              <div className="grid max-md:divide-y max-md:divide-slate-100 max-md:dark:divide-slate-800 md:grid-cols-3 md:gap-3">
                <QuickRangeFilter label="ROE" range={ROE_RANGE} value={roeRange} onChange={setRoeRange} valueFormatter={(n) => `${n}%`} presets={[{ label: 'Tất cả', ...ROE_RANGE }, { label: '< 10%', min: -20, max: 10 }, { label: '10–20%', min: 10, max: 20 }, { label: '> 20%', min: 20, max: 40 }]} />
                <QuickRangeFilter label={t.netMargin} range={NET_MARGIN_RANGE} value={netMarginRange} onChange={setNetMarginRange} valueFormatter={(n) => `${n}%`} presets={[{ label: 'Tất cả', ...NET_MARGIN_RANGE }, { label: 'Âm', min: -30, max: 0 }, { label: '0–15%', min: 0, max: 15 }, { label: '> 15%', min: 15, max: 50 }]} />
                <QuickRangeFilter label={t.grossMargin} range={GROSS_MARGIN_RANGE} value={grossMarginRange} onChange={setGrossMarginRange} valueFormatter={(n) => `${n}%`} presets={[{ label: 'Tất cả', ...GROSS_MARGIN_RANGE }, { label: '< 20%', min: -10, max: 20 }, { label: '20–40%', min: 20, max: 40 }, { label: '> 40%', min: 40, max: 80 }]} />
              </div>
            )}
            {activeTab === 'growth' && (
              <div className="grid max-md:divide-y max-md:divide-slate-100 max-md:dark:divide-slate-800 md:grid-cols-2 md:gap-3 md:max-w-lg">
                <QuickRangeFilter label={t.revenueGrowth} range={REVENUE_GROWTH_RANGE} value={revGrowthRange} onChange={setRevGrowthRange} valueFormatter={(n) => `${n}%`} presets={[{ label: 'Tất cả', ...REVENUE_GROWTH_RANGE }, { label: 'Âm', min: -100, max: 0 }, { label: '0–20%', min: 0, max: 20 }, { label: '> 20%', min: 20, max: 300 }]} />
                <QuickRangeFilter label={t.profitGrowth} range={NET_PROFIT_GROWTH_RANGE} value={npGrowthRange} onChange={setNpGrowthRange} valueFormatter={(n) => `${n}%`} presets={[{ label: 'Tất cả', ...NET_PROFIT_GROWTH_RANGE }, { label: 'Âm', min: -100, max: 0 }, { label: '0–20%', min: 0, max: 20 }, { label: '> 20%', min: 20, max: 300 }]} />
              </div>
            )}
          </div>

          {/* Mobile done button */}
          <div className="sticky bottom-0 rounded-b-xl border-t border-slate-200 bg-white p-3 md:hidden dark:border-slate-800 dark:bg-slate-900">
            <button onClick={() => setFiltersOpen(false)} className="h-11 w-full rounded-lg bg-indigo-600 text-sm font-semibold text-white">
              {t.done} · {summary}
            </button>
          </div>
        </div>

        {/* Results */}
        <div className="rounded-xl border border-slate-200 bg-white p-3 dark:border-slate-800 dark:bg-slate-900 md:p-5">
          <div className="flex items-center justify-between gap-2 mb-3">
            <p className="text-sm font-semibold text-slate-600 tabular-nums dark:text-slate-300">{summary}</p>
            <div className="flex gap-2">
              <select aria-label={localizedCopy[lang].app_lang_screener_page.sortBy} className="h-10 min-w-0 rounded-lg border border-slate-300 bg-white px-2 text-sm text-slate-900 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-100" value={sortBy} onChange={(e) => setSortBy(e.target.value as ScreenerSortKey)}>
                {SORT_OPTIONS.map((x) => <option key={x.value} value={x.value}>{(localizedCopy[lang].app_lang_screener_page.sortLabels as Partial<Record<ScreenerSortKey, string>>)[x.value] ?? x.label}</option>)}
              </select>
              <select aria-label={localizedCopy[lang].app_lang_screener_page.sortOrder} className="h-10 min-w-0 rounded-lg border border-slate-300 bg-white px-2 text-sm text-slate-900 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-100" value={sortOrder} onChange={(e) => setSortOrder(e.target.value as 'asc' | 'desc')}>
                <option value="desc">↓</option>
                <option value="asc">↑</option>
              </select>
            </div>
          </div>

          <SegmentedControl className="mb-1 sm:hidden" ariaLabel={t.results} value={activeTab} onChange={setActiveTab} options={TABS} />
          <div className="divide-y divide-slate-100 dark:divide-slate-800 sm:hidden">
            {items.map(row => {
              const selected = selectedSymbols.includes(row.ticker);
              return <article key={row.ticker} className="py-3">
                <div className="flex items-start gap-1">
                  <label className="-ml-2 -mt-2.5 flex h-11 w-9 shrink-0 cursor-pointer items-center justify-center">
                    <input type="checkbox" className="h-4 w-4 accent-indigo-600" checked={selected} disabled={!selected && selectedSymbols.length >= 5} onChange={() => toggleComparison(row.ticker)} aria-label={`${localizedCopy[lang].app_lang_screener_page.compare} ${row.ticker}`} />
                  </label>
                  <StockLink symbol={row.ticker} href={localizedPath(`/stock/${row.ticker}`, lang)} className="flex min-w-0 flex-1 justify-between gap-3">
                    <span className="min-w-0">
                      <span className="flex items-baseline gap-2">
                        <span className="text-base font-bold text-indigo-700 dark:text-indigo-400">{row.ticker}</span>
                        <span className="text-xs text-slate-500">{exchangeLabel(row)}</span>
                      </span>
                      <span className="block truncate text-xs text-slate-500 dark:text-slate-400">{(lang !== 'vi' && englishNames[row.ticker]) || row.name || row.ticker} · {sectorName(row.sector || '—', lang)}</span>
                    </span>
                    <span className="shrink-0 text-right tabular-nums">
                      <span className="block text-base font-semibold">{fmtNum(row.marketPrice, 0)}</span>
                      <span className={`block text-xs font-medium ${changeColor(row.dailyPriceChangePercent)}`}>{fmtSignedPct(row.dailyPriceChangePercent)}</span>
                    </span>
                  </StockLink>
                </div>
                <dl className="mt-2 grid grid-cols-4 gap-2 pl-8">
                  {phoneMetrics(row).map(([label, value, color]) => <div key={label} className="min-w-0"><dt className="truncate text-[11px] text-slate-500">{label}</dt><dd className={`text-sm tabular-nums ${color ?? ''}`}>{value}</dd></div>)}
                </dl>
              </article>;
            })}
          </div>
          <div className="hidden overflow-x-auto sm:block">
            <DataTable variant="compact" className="min-w-[480px]">
              <thead>
                <tr className="text-left">
                  <th><span className="sr-only">{localizedCopy[lang].app_lang_screener_page.compare}</span></th>
                  <th>{t.ticker}</th>
                  <th className="text-right">{t.price}</th>
                  {hasValuationData && (
                    <th className="text-right" title={t.intrinsicHint}>
                      {t.intrinsic} <span className="hidden sm:inline text-slate-400 font-normal">({t.grade})</span>
                    </th>
                  )}
                  {hasValuationData && <th className="text-right">{t.upside}</th>}
                  <th className="text-right hidden sm:table-cell">{t.marketCapShort}</th>
                  <th className="text-right">P/E</th>
                  <th className="text-right hidden sm:table-cell">P/B</th>
                  <th className="text-right">ROE</th>
                  <th className="text-right hidden md:table-cell">{t.netMarginShort}</th>
                  <th className="text-right hidden md:table-cell">{t.revenueGrowthShort}</th>
                  <th className="text-right hidden md:table-cell">{t.profitGrowthShort}</th>
                </tr>
              </thead>
              <tbody>
                {items.map((row) => {
                  const upside = row.upsidePct;
                  return (
                    <tr key={row.ticker} className="border-b border-slate-100 dark:border-slate-800/60">
                      <td><input type="checkbox" checked={selectedSymbols.includes(row.ticker)} disabled={!selectedSymbols.includes(row.ticker) && selectedSymbols.length >= 5} onChange={() => toggleComparison(row.ticker)} aria-label={`${localizedCopy[lang].app_lang_screener_page.compare} ${row.ticker}`} /></td>
                      <td>
                        <StockLink symbol={row.ticker} href={localizedPath(`/stock/${row.ticker}`, lang)} className="font-semibold text-indigo-600 dark:text-indigo-400 hover:underline">
                          {row.ticker}
                        </StockLink>
                        <div className="text-xs text-slate-400 truncate max-w-[90px] sm:max-w-none">
                          {exchangeLabel(row)} · {sectorName(row.sector || '-', lang)}
                        </div>
                      </td>
                      <td className="text-right">{fmtNum(row.marketPrice, 0)}</td>
                      {hasValuationData && (
                        <td className="text-right text-slate-500 dark:text-slate-400">
                          {row.intrinsicValue != null ? fmtNum(row.intrinsicValue, 0) : '—'}
                        </td>
                      )}
                      {hasValuationData && (
                        <td className={`text-right ${upsideColor(upside)}`}>
                          {upside != null ? `${upside >= 0 ? '+' : ''}${upside.toFixed(1)}%` : '—'}
                        </td>
                      )}
                      <td className="text-right hidden sm:table-cell">{fmtMCap(row.marketCap)}</td>
                      <td className="text-right">{fmtNum(row.ttmPe, 1)}</td>
                      <td className="text-right hidden sm:table-cell">{fmtNum(row.ttmPb, 1)}</td>
                      <td className="text-right">{fmtPct(row.ttmRoe)}</td>
                      <td className="text-right hidden md:table-cell">{fmtPct(row.netMargin)}</td>
                      <td className="text-right hidden md:table-cell">{fmtPct(row.revenueGrowthYoy)}</td>
                      <td className="text-right hidden md:table-cell">{fmtPct(row.npatmiGrowthYoyQm1)}</td>
                    </tr>
                  );
                })}
              </tbody>
            </DataTable>
          </div>

          {!loading && items.length === 0 && <div className="py-10 text-center text-sm text-slate-500">{t.noResults}</div>}
          <div className="mt-4">
            <Pagination page={page} totalPages={totalPages} onPageChange={setPage} disabled={loading} />
          </div>
        </div>
        <details className="rounded-xl border border-slate-200 p-3 text-xs text-slate-600 dark:border-slate-700 dark:text-slate-300">
          <summary className="cursor-pointer font-semibold">{localizedCopy[lang].app_lang_screener_page.dataSourcesTimestampsMetricGuide}</summary>
          <p className="mt-2">{localizedCopy[lang].app_lang_screener_page.sourceLocallyStoredVietcapVCIData}</p>
          <p className="mt-2">{localizedCopy[lang].app_lang_screener_page.priceVNDShareGrowthAndMargins}</p>
          <p className="mt-2">{localizedCopy[lang].app_lang_screener_page.theAPIDoesNotExposeReporting}</p>
          <p className="mt-2">{localizedCopy[lang].app_lang_screener_page.guidePEPriceEarningsPer}</p>
          {receivedAt && <p className="mt-2">{localizedCopy[lang].app_lang_screener_page.screenResponseReceivedAt}: {receivedAt}{loading ? (localizedCopy[lang].app_lang_screener_page.refreshing) : error ? (localizedCopy[lang].app_lang_screener_page.refreshFailedPreviousDataMayRemain) : ''}</p>}
        </details>
      </div>
    </div>
  );
}
