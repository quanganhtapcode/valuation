'use client';


import { localizedCopy } from '@/lib/localizedCopy';
import { RiFilterLine, RiSearchLine } from '@remixicon/react';
import Link from 'next/link';
import dynamic from 'next/dynamic';
import { useRouter } from 'next/navigation';
import FundsTabs from '@/components/Funds/FundsTabs';
import IssuerLogo from '@/components/Funds/IssuerLogo';
import { fundIssuers } from '@/lib/fundIssuers';
import { fundDetailCopy } from '@/lib/fundDetailCopy';
import { useCallback, useMemo, useState } from 'react';
import { useVisiblePolling } from '@/hooks/useVisiblePolling';
import { useLanguage } from '@/contexts/LanguageContext';
import { formatFundDisplayName } from '@/lib/fundDisplayName';
import { fundsCopy } from '@/lib/fundsCopy';
import { fetchFundPrices, type FundPrice, type FundSnapshot } from '@/lib/fundsApi';

type SortKey = 'short_name' | 'fund_owner_name' | 'nav' | 'nav_change_12m' | 'nav_change_36m_annualized';

const FundsComparison = dynamic(() => import('@/components/Funds/FundsComparison'), {
    loading: () => <div aria-busy="true" className="h-[520px] animate-pulse rounded-lg bg-slate-100 dark:bg-slate-800" />,
});
const fundRefreshDelay = () => 300000;

export default function FundsClient({ initial }: { initial: FundSnapshot | null }) {
    const router = useRouter();
    const { lang } = useLanguage();
    const t = fundsCopy[lang];
    const headings = fundDetailCopy[lang];
    const locale = { vi: 'vi-VN', en: 'en-US' }[lang];
    const prefetchFund = (symbol: string) => router.prefetch(`/${lang}/funds/${encodeURIComponent(symbol)}`);
    const numberFormatter = useMemo(() => new Intl.NumberFormat(locale, { maximumFractionDigits: 2 }), [locale]);
    const [snapshot, setSnapshot] = useState(initial);
    const [loading, setLoading] = useState(!initial);
    const [error, setError] = useState(false);
    const [tab, setTab] = useState<'nav' | 'compare'>('nav');
    const [comparisonVisited, setComparisonVisited] = useState(false);
    const [search, setSearch] = useState('');
    const [mobileVisible, setMobileVisible] = useState(12);
    const [fundType, setFundType] = useState('');
    const [fundManager, setFundManager] = useState('');
    const [filtersOpen, setFiltersOpen] = useState(false);
    const filterCount = Number(Boolean(fundType)) + Number(Boolean(fundManager));
    const mobileSortLabels: Record<SortKey, string> = {
        short_name: t.sortName, fund_owner_name: t.sortManager, nav: 'NAV',
        nav_change_12m: t.sortYear, nav_change_36m_annualized: t.sortThree,
    };
    const [sort, setSort] = useState<{ key: SortKey; descending: boolean }>({ key: 'nav_change_12m', descending: true });
    const load = useCallback(async () => {
        setLoading(true);
        try {
            const result = await fetchFundPrices();
            if (!result.success) throw new Error('Unavailable snapshot');
            setSnapshot(result);
            setError(false);
        } catch { setError(true); }
        finally { setLoading(false); }
    }, []);
    useVisiblePolling(load, fundRefreshDelay, !initial);
    const types = useMemo(() => [...new Set((snapshot?.data ?? []).map(row => row.fund_type).filter(Boolean))].sort(), [snapshot]);
    const managers = useMemo(() => [...new Set((snapshot?.data ?? []).map(row => row.fund_owner_name).filter(Boolean))]
        .sort((a, b) => (fundIssuers[a]?.shortName || formatFundDisplayName(a)).localeCompare(fundIssuers[b]?.shortName || formatFundDisplayName(b), locale)), [snapshot, locale]);
    const rows = useMemo(() => {
        const query = search.trim().toLocaleLowerCase();
        const filtered = (snapshot?.data ?? []).filter(row => (!fundType || row.fund_type === fundType) &&
            (!fundManager || row.fund_owner_name === fundManager) &&
            `${row.short_name} ${row.name} ${row.fund_owner_name} ${fundIssuers[row.fund_owner_name]?.shortName ?? ''}`.toLocaleLowerCase().includes(query));
        return filtered.sort((a, b) => {
            const av = sort.key === 'fund_owner_name' ? fundIssuers[a.fund_owner_name]?.shortName || a.fund_owner_name : a[sort.key];
            const bv = sort.key === 'fund_owner_name' ? fundIssuers[b.fund_owner_name]?.shortName || b.fund_owner_name : b[sort.key];
            if (av == null) return bv == null ? 0 : 1;
            if (bv == null) return -1;
            const diff = typeof av === 'number' && typeof bv === 'number' ? av - bv : String(av).localeCompare(String(bv));
            return sort.descending ? -diff : diff;
        });
    }, [snapshot, search, fundType, fundManager, sort]);
    function changeSort(key: SortKey) {
        setSort(current => ({ key, descending: current.key === key ? !current.descending : key !== 'short_name' && key !== 'fund_owner_name' }));
    }
    function typeLabel(value: string) {
        const name = value.toLowerCase();
        if (name.includes('cổ phiếu') || name.includes('stock')) return lang === 'vi' ? `Quỹ ${t.equity.toLowerCase()}` : t.equity;
        if (name.includes('trái phiếu') || name.includes('bond')) return lang === 'vi' ? `Quỹ ${t.bond.toLowerCase()}` : t.bond;
        if (name.includes('cân bằng') || name.includes('balanced')) return lang === 'vi' ? `Quỹ ${t.balanced.toLowerCase()}` : t.balanced;
        return value;
    }
    function percent(value: number | null) {
        if (value == null) return <span className="text-slate-400">—</span>;
        return <span className={value > 0 ? 'text-emerald-600 dark:text-emerald-400' : value < 0 ? 'text-rose-600 dark:text-rose-400' : 'text-slate-500'}>
            {numberFormatter.format(value)}%
        </span>;
    }
    const columns: { key: SortKey; label: string }[] = [
        { key: 'short_name', label: t.name }, { key: 'fund_owner_name', label: t.issuer },
        { key: 'nav', label: t.nav },
        { key: 'nav_change_12m', label: t.year }, { key: 'nav_change_36m_annualized', label: t.annualized },
    ];
    return <div className="min-h-screen bg-slate-50 text-slate-900 dark:bg-slate-950 dark:text-slate-100">
        <section className="mx-auto max-w-[1600px] space-y-4 p-4 md:p-6">
        <header className="mb-3 sm:mb-5">
            <h1 className="text-2xl font-bold leading-tight tracking-tight text-slate-900 sm:text-3xl md:text-4xl dark:text-slate-100">{headings.title} <span className="text-blue-600 dark:text-blue-400">{headings.accent}</span></h1>
            <div className="mt-2 hidden h-1 w-32 rounded bg-blue-500 sm:block" />
            <p className="mt-3 hidden max-w-4xl text-sm text-slate-600 sm:block md:text-base dark:text-slate-300">{t.description}</p>
            <div className="mt-2 sm:mt-5" />
            <FundsTabs value={tab} onChange={value => { setTab(value); if (value === 'compare') setComparisonVisited(true); }} />
        </header>
        {(error || snapshot?.stale) && <p role="status" className="mb-4 rounded-xl bg-amber-50 px-4 py-3 text-sm text-amber-800 dark:bg-amber-950/40 dark:text-amber-300">{snapshot ? t.stale : t.error}</p>}
        <div id="fund-panel-compare" role="tabpanel" aria-labelledby="fund-tab-compare" hidden={tab !== 'compare'}>{comparisonVisited && <FundsComparison funds={snapshot?.data ?? []} />}</div>
        <div id="fund-panel-nav" role="tabpanel" aria-labelledby="fund-tab-nav" hidden={tab !== 'nav'} className="overflow-hidden border-y border-slate-200 bg-white dark:border-slate-800 dark:bg-slate-900">
            <div className="grid grid-cols-[minmax(0,1fr)_auto] gap-2 px-3 pt-3 sm:flex sm:flex-wrap sm:gap-3 sm:border-b sm:border-slate-100 sm:p-4 dark:sm:border-slate-800">
                <div className="relative min-w-0 sm:w-80">
                    <RiSearchLine aria-hidden="true" className="pointer-events-none absolute left-3 top-3 size-4 text-slate-400 sm:hidden" />
                    <input type="search" aria-label={t.search} value={search} onChange={event => { setSearch(event.target.value); setMobileVisible(12); }}
                        placeholder={t.search} className="peer h-10 w-full rounded-lg border border-slate-200 bg-transparent py-2 pl-9 pr-2 text-base outline-none placeholder:text-transparent focus:border-blue-500 sm:h-auto sm:px-3 sm:text-sm sm:placeholder:text-slate-400 dark:border-slate-700" />
                    <span aria-hidden="true" className="pointer-events-none absolute left-9 top-2.5 hidden text-sm text-slate-500 peer-placeholder-shown:max-sm:block dark:text-slate-400">{t.quickSearch}</span>
                </div>
                <button type="button" aria-expanded={filtersOpen} aria-controls="fund-filters" onClick={() => setFiltersOpen(open => !open)}
                    className={`inline-flex h-10 items-center gap-1.5 rounded-lg border px-3 text-sm font-medium sm:hidden ${filtersOpen || filterCount ? 'border-blue-300 bg-blue-50 text-blue-700 dark:border-blue-700 dark:bg-blue-950 dark:text-blue-300' : 'border-slate-200 dark:border-slate-700'}`}>
                    <RiFilterLine aria-hidden="true" className="size-4" />{t.filters}
                    {filterCount > 0 && <span className="rounded-full bg-blue-600 px-1.5 text-xs text-white">{filterCount}</span>}
                </button>
                <div id="fund-filters" className={`col-span-2 min-w-0 gap-2 sm:contents ${filtersOpen ? 'grid' : 'hidden'}`}>
                    <select aria-label={t.type} value={fundType} onChange={event => { setFundType(event.target.value); setMobileVisible(12); }} className="min-w-0 w-full rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm sm:w-auto dark:border-slate-700 dark:bg-slate-900">
                        <option value="">{t.allTypes}</option>{types.map(type => <option key={type} value={type}>{typeLabel(type)}</option>)}
                    </select>
                    <select aria-label={t.manager} value={fundManager} onChange={event => { setFundManager(event.target.value); setMobileVisible(12); }} className="w-full min-w-0 rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm sm:w-80 dark:border-slate-700 dark:bg-slate-900">
                        <option value="">{t.allManagers}</option>{managers.map(manager => <option key={manager} value={manager}>{fundIssuers[manager]?.shortName || formatFundDisplayName(manager)}</option>)}
                    </select>
                    {filterCount > 0 && <button type="button" className="justify-self-end py-1 text-sm font-medium text-blue-600 sm:hidden dark:text-blue-400"
                        onClick={() => { setFundType(''); setFundManager(''); setMobileVisible(12); }}>{t.reset}</button>}
                </div>
            </div>
            <div className="hidden overflow-x-auto md:block"><table className="w-full min-w-[960px] table-fixed text-left text-sm">
                <thead className="border-b border-slate-200 text-sm font-semibold text-slate-700 dark:border-slate-800 dark:text-slate-300"><tr>
                    {columns.map(column => <th key={column.key} scope="col" className={`px-3 py-3 font-semibold md:px-4 ${column.key === 'short_name' || column.key === 'fund_owner_name' ? 'text-left' : 'text-right'}`} aria-sort={sort.key === column.key ? sort.descending ? 'descending' : 'ascending' : 'none'}>
                        <button className="inline-flex items-center gap-2" onClick={() => changeSort(column.key)}><span>{column.label}</span><span aria-hidden="true" className={sort.key === column.key ? 'text-blue-600' : 'text-slate-300'}>{sort.key === column.key && !sort.descending ? '▴' : '▾'}</span></button>
                    </th>)}
                </tr></thead>
                <tbody className="divide-y divide-slate-100 dark:divide-slate-800">{rows.map((row: FundPrice) => <tr key={row.short_name} className="transition-colors hover:bg-slate-50 dark:hover:bg-slate-800/60">
                    <td className="px-3 py-3.5 md:px-4"><div className="flex items-center gap-3">
                        <IssuerLogo manager={row.fund_owner_name} />
                        <div className="min-w-0"><Link prefetch={false} onMouseEnter={() => prefetchFund(row.short_name)} onFocus={() => prefetchFund(row.short_name)} onTouchStart={() => prefetchFund(row.short_name)} href={`/${lang}/funds/${encodeURIComponent(row.short_name)}`} title={formatFundDisplayName(row.name)} aria-label={`${row.short_name} — ${formatFundDisplayName(row.name)}`} className="font-semibold text-blue-600 hover:underline dark:text-blue-400">{row.short_name}</Link>
                            <div className="mt-0.5 text-xs text-slate-500 dark:text-slate-400">{typeLabel(row.fund_type)}</div>
                        </div>
                    </div></td>
                    <td className="px-3 py-3.5 md:px-4" title={formatFundDisplayName(row.fund_owner_name)}>{fundIssuers[row.fund_owner_name]?.shortName || formatFundDisplayName(row.fund_owner_name)}</td>
                    <td className="px-3 py-3.5 md:px-4 text-right font-medium tabular-nums">
                        <div>{numberFormatter.format(row.nav)}</div>
                        <div className="mt-0.5 whitespace-nowrap text-xs font-normal text-slate-400">{t.navAsOf} {row.nav_update_at ? row.nav_update_at.replace(/^(\d{4})-(\d{2})-(\d{2})$/, '$3/$2/$1') : '—'}</div>
                    </td>
                    {[row.nav_change_12m, row.nav_change_36m_annualized].map((value, index) => <td key={index} className="px-3 py-3.5 md:px-4 text-right font-semibold tabular-nums">{percent(value)}</td>)}
                </tr>)}</tbody>
            </table></div>
            <div className="divide-y divide-slate-100 md:hidden dark:divide-slate-800">
                <div className="flex items-center justify-between gap-2 px-3 py-1 text-xs text-slate-500 dark:text-slate-400"><span aria-live="polite">{rows.length} {t.result}</span><select aria-label={localizedCopy[lang].app_lang_funds_FundsClient.sortFunds} value={`${sort.key}:${sort.descending}`} onChange={event => { const [key, descending] = event.target.value.split(':'); setSort({ key: key as SortKey, descending: descending === 'true' }); }} className="min-w-0 max-w-[65%] bg-transparent py-2 text-right font-medium text-slate-700 dark:bg-slate-900 dark:text-slate-200">{columns.flatMap(column => [false, true].map(descending => <option key={`${column.key}:${descending}`} value={`${column.key}:${descending}`}>{mobileSortLabels[column.key]} {descending ? '↓' : '↑'}</option>))}</select></div>
                {rows.slice(0, mobileVisible).map(row => <article key={row.short_name} className="px-3 py-3">
                    <div className="flex items-center justify-between gap-3"><div className="flex min-w-0 items-center gap-2"><IssuerLogo manager={row.fund_owner_name} /><div className="min-w-0"><Link prefetch={false} onMouseEnter={() => prefetchFund(row.short_name)} onFocus={() => prefetchFund(row.short_name)} onTouchStart={() => prefetchFund(row.short_name)} href={`/${lang}/funds/${encodeURIComponent(row.short_name)}`} title={formatFundDisplayName(row.name)} className="text-sm font-semibold text-blue-600 dark:text-blue-400">{row.short_name}</Link><p className="truncate text-[11px] text-slate-500">{fundIssuers[row.fund_owner_name]?.shortName || formatFundDisplayName(row.fund_owner_name)}</p></div></div><div className="shrink-0 text-right"><p className="text-sm font-semibold tabular-nums">{numberFormatter.format(row.nav)}</p><p className="text-[10px] text-slate-400">{row.nav_update_at || '—'}</p></div></div>
                    <div className="mt-2 flex items-center justify-between gap-2 text-[11px]"><span className="text-slate-500">{typeLabel(row.fund_type)}</span><span className="whitespace-nowrap">{localizedCopy[lang].app_lang_funds_FundsClient.text1y} <span className="font-semibold">{percent(row.nav_change_12m)}</span></span><span className="whitespace-nowrap">{localizedCopy[lang].app_lang_funds_FundsClient.text3yAnn} <span className="font-semibold">{percent(row.nav_change_36m_annualized)}</span></span></div>
                </article>)}
                {rows.length > mobileVisible && <button type="button" onClick={() => setMobileVisible(count => count + 12)} className="w-full py-3 text-sm font-medium text-blue-600 dark:text-blue-400">{localizedCopy[lang].app_lang_funds_FundsClient.showMoreFunds} ({Math.min(mobileVisible, rows.length)}/{rows.length})</button>}
            </div>
            {!rows.length && <p role="status" className="p-10 text-center text-sm text-slate-500">{loading ? t.loading : error ? t.error : t.empty}</p>}
            <div className="flex flex-wrap justify-between gap-2 px-4 py-3 text-xs text-slate-500"><a href="https://fmarket.vn/" target="_blank" rel="noreferrer" className="hover:text-blue-600">{t.source}</a></div>
        </div>
        </section>
    </div>;
}
