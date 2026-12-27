'use client';

import PageHeader from '@/components/layout/PageHeader';
import { DataTable, SortableHeader } from '@/components/ui/DataTable';
import { apiFetch } from '@/lib/api/fetch';

import { apiUrl } from '@/lib/api/core';

import StockLink from '@/components/StockLink';
import { useEffect, useMemo, useState } from 'react';
import { useI18n } from '@/contexts/LanguageContext';
import { translations } from '@/lib/i18n/translations';
import { localizedPath } from '@/lib/i18n/localePath';

type Release = {
    ticker: string;
    name: string;
    name_en: string;
    public_date: string;
    revenue: number | null;
    revenue_yoy: number | null;
    revenue_qoq: number | null;
    net_income: number | null;
    net_income_yoy: number | null;
    net_income_qoq: number | null;
};

type EarningsReleases = {
    quarter: string | null;
    releases: Release[];
    updated_at: string;
};

type SortKey = 'public_date' | 'ticker' | 'revenue' | 'revenue_yoy' | 'revenue_qoq' | 'net_income' | 'net_income_yoy' | 'net_income_qoq';
type SortDirection = 'asc' | 'desc';

const fmtBn = (value: number | null, locale: string, unit: string) => value == null
    ? '—'
    : `${(value / 1_000_000_000).toLocaleString(locale, { maximumFractionDigits: 1 })} ${unit}`;

const fmtPct = (value: number | null, locale: string) => value == null
    ? '—'
    : `${value >= 0 ? '+' : ''}${value.toLocaleString(locale, { maximumFractionDigits: 1 })}%`;

function ChangeCell({ value, locale }: { value: number | null; locale: string }) {
    const tone = value == null || value === 0 ? 'text-slate-500 dark:text-slate-400'
        : value < 0 ? 'text-rose-600 dark:text-rose-400' : 'text-emerald-600 dark:text-emerald-400';
    return <td className={`text-right ${tone}`}>{fmtPct(value, locale)}</td>;
}

export default function EarningsPage() {
    const { lang, locale } = useI18n();
    const [data, setData] = useState<EarningsReleases | null>(null);
    const [error, setError] = useState(false);
    const [sortKey, setSortKey] = useState<SortKey>('public_date');
    const [sortDirection, setSortDirection] = useState<SortDirection>('desc');

    const copy = translations[lang].pages.earnings;
    const columns: { key: SortKey; label: string }[] = [
        { key: 'public_date', label: copy.published }, { key: 'ticker', label: copy.company },
        { key: 'revenue', label: copy.revenue }, { key: 'revenue_yoy', label: 'YoY' },
        { key: 'revenue_qoq', label: 'QoQ' }, { key: 'net_income', label: copy.netIncome },
        { key: 'net_income_yoy', label: 'YoY' }, { key: 'net_income_qoq', label: 'QoQ' },
    ];

    useEffect(() => {
        apiFetch(apiUrl('/market/earnings-releases'))
            .then(response => response.ok ? response.json() : Promise.reject())
            .then(setData)
            .catch(() => setError(true));
    }, []);

    const sortedReleases = useMemo(() => {
        if (!data) return [];
        return [...data.releases].sort((a, b) => {
            const aValue = a[sortKey];
            const bValue = b[sortKey];
            if (aValue == null) return 1;
            if (bValue == null) return -1;
            const result = typeof aValue === 'number' && typeof bValue === 'number'
                ? aValue - bValue
                : String(aValue).localeCompare(String(bValue));
            return sortDirection === 'asc' ? result : -result;
        });
    }, [data, sortDirection, sortKey]);

    const handleSort = (column: SortKey) => {
        if (column === sortKey) {
            setSortDirection(direction => direction === 'asc' ? 'desc' : 'asc');
        } else {
            setSortKey(column);
            setSortDirection('desc');
        }
    };

    return (
        <div className="min-h-screen text-slate-900 dark:text-slate-100">
            <div className="page-shell space-y-4">
                <PageHeader title={copy.title} accent={copy.accent} color="emerald" note={data?.quarter}
                    subtitle={`${data?.quarter ? `${data.quarter} · ` : ''}${copy.description}`} />

                {error && <p className="rounded-xl border border-rose-200 bg-rose-50 p-4 text-sm text-rose-700 dark:border-rose-900/60 dark:bg-rose-950/30 dark:text-rose-300">{copy.error}</p>}
                {!data && !error && <p className="rounded-xl border border-slate-200 bg-white p-4 text-sm text-slate-500 dark:border-slate-800 dark:bg-slate-900 dark:text-slate-400">{copy.loading}</p>}

                {data && (
                    <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white shadow-sm dark:border-slate-800 dark:bg-slate-900">
                        <DataTable className="min-w-[980px]">
                            <thead className="text-left">
                            <tr>
                                {columns.map(({ key, label }) => (
                                    <SortableHeader key={key} align={key === 'public_date' || key === 'ticker' ? 'left' : 'right'}
                                        direction={sortKey === key ? sortDirection : undefined} onSort={() => handleSort(key)}>
                                        {label}
                                    </SortableHeader>
                                ))}
                            </tr>
                        </thead>
                            <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                            {sortedReleases.map(item => (
                                <tr key={item.ticker}>
                                    <td className="whitespace-nowrap text-slate-500 dark:text-slate-400">{new Date(item.public_date).toLocaleDateString(locale)}</td>
                                    <td>
                                        <StockLink symbol={item.ticker} href={localizedPath(`/stock/${item.ticker}`, lang)} className="font-semibold text-emerald-700 hover:underline dark:text-emerald-400">{item.ticker}</StockLink>
                                        <span className="ml-2 text-slate-600 dark:text-slate-300">{lang === 'vi' ? item.name : item.name_en || item.name}</span>
                                    </td>
                                    <td className="whitespace-nowrap text-right">{fmtBn(item.revenue, locale, translations[lang].units.billionVnd)}</td>
                                    <ChangeCell value={item.revenue_yoy} locale={locale} />
                                    <ChangeCell value={item.revenue_qoq} locale={locale} />
                                    <td className="whitespace-nowrap text-right">{fmtBn(item.net_income, locale, translations[lang].units.billionVnd)}</td>
                                    <ChangeCell value={item.net_income_yoy} locale={locale} />
                                    <ChangeCell value={item.net_income_qoq} locale={locale} />
                                </tr>
                            ))}
                        </tbody>
                    </DataTable>
                </div>
                )}
            </div>
        </div>
    );
}
