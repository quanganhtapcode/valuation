'use client';

import { DataTable } from '@/components/ui/DataTable';
import React, { useEffect, useRef, useState } from 'react';
import { cx } from '@/lib/utils';
import type { Lang } from '@/lib/i18n/translations';
import { translations } from '@/lib/i18n/translations';
import { localizedCopy } from '@/lib/i18n/copy';
import { cellText, periodSortKey, renderPeriod } from './format';

// Broker notes run to 642 lines; render more as the reader scrolls down.
const BATCH = 120;
const INDENT: Record<number, string> = { 0: 'font-semibold text-gray-900 dark:text-white', 2: '!pl-8', 4: '!pl-12' };

type Row = { id?: number; open?: boolean; key: string; label: string; indent?: number; unit?: 'number' | 'percent'; isPct?: boolean; isMultiple?: boolean };

/** A line's name; lines with details under them fold and unfold. */
function LineLabel({ line, onToggle }: { line: Row; onToggle?: (id: number) => void }) {
    if (line.open === undefined || line.id === undefined || !onToggle) {
        return <span className="block whitespace-normal break-words">{line.label}</span>;
    }
    return (
        <button type="button" aria-expanded={line.open} onClick={() => onToggle(line.id!)}
            className="-my-1 flex w-full items-start gap-1.5 rounded py-1 text-left hover:text-blue-700 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-blue-500 dark:hover:text-blue-300">
            <span className="min-w-0 whitespace-normal break-words">{line.label}</span>
            <svg aria-hidden viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"
                className={cx('mt-1 h-3 w-3 shrink-0 text-slate-400 transition-transform', line.open ? 'rotate-180' : '')}>
                <path d="m6 9 6 6 6-6" />
            </svg>
        </button>
    );
}

// ── Sectioned Table Component ─────────────────────────────────────────────────

export function SectionedTable({
    sections,
    rows,
    getSectionTitle,
    divisor,
    unitLabel,
    showAllRows = false,
    onToggle,
    allOpen = false,
    onToggleAll,
    lang = 'vi',
}: {
    sections: { title: string; rows: Row[]; isPctSection?: boolean }[];
    rows: any[];
    getSectionTitle?: (rawTitle: string) => string;
    divisor?: number;
    unitLabel?: string;
    showAllRows?: boolean;
    onToggle?: (id: number) => void;
    allOpen?: boolean;
    onToggleAll?: () => void;
    lang?: Lang;
}) {
    const copy = translations[lang].financials;
    const [mobilePeriodKey, setMobilePeriodKey] = useState('');
    const [limit, setLimit] = useState(BATCH);
    const endRef = useRef<HTMLDivElement>(null);
    const hasMore = sections.some(section => section.rows.length > limit);
    useEffect(() => {
        if (!hasMore || !endRef.current) return;
        const observer = new IntersectionObserver(([entry]) => {
            if (entry.isIntersecting) setLimit(count => count + BATCH);
        }, { rootMargin: '1200px' });
        observer.observe(endRef.current);
        return () => observer.disconnect();
    }, [hasMore, limit, rows]);
    if (!rows || rows.length === 0) {
        return <div className="text-center py-8 text-gray-400 text-sm">{copy.noData}</div>;
    }

    const displayRows = [...rows].sort((a, b) => periodSortKey(b) - periodSortKey(a));
    const periodKey = (row: any) => `${row?.year ?? row?.year_report ?? ''}-${row?.quarter ?? row?.quarter_report ?? 0}`;
    const latestMobileRow = [...displayRows].sort((a, b) => periodSortKey(b) - periodSortKey(a))[0];
    const mobileRow = displayRows.find(row => periodKey(row) === mobilePeriodKey) ?? latestMobileRow ?? displayRows[0];

    // Companies report different items: drop rows without data, then headings left without rows.
    const shown = sections.map(section => ({
        ...section,
        rows: showAllRows ? section.rows.slice(0, limit) : section.rows.filter(({ key, isMultiple }) =>
            displayRows.some(row => Math.abs(Number(row[key] ?? 0)) > (isMultiple ? 0.001 : 0.01))),
    })).filter(section => section.rows.length > 0);
    if (shown.length === 0) {
        return <div className="text-center py-8 text-gray-400 text-sm">{copy.noData}</div>;
    }

    const getDisplayValue = (row: any, line: Row, isPct: boolean) =>
        cellText(row, { ...line, isPct }, divisor ?? 1_000_000_000, showAllRows);

    const toggleAll = onToggleAll && (
        <button type="button" onClick={onToggleAll} className="whitespace-nowrap rounded text-xs font-medium text-blue-700 hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-blue-500 dark:text-blue-300">
            {allOpen ? copy.collapseAll : copy.expandAll}
        </button>
    );

    return (
        <>
            <div className="space-y-2 px-1 pb-1 md:hidden">
                <div className="flex items-center justify-between gap-3 px-3 pt-2">
                    <div className="flex items-center gap-3">
                        <span className="text-xs text-gray-400 dark:text-slate-500">{unitLabel}</span>
                        {toggleAll}
                    </div>
                    {mobileRow && (
                        <label className="sr-only" htmlFor="financial-mobile-period">{localizedCopy[lang].components_StockDetail_KeyStatsTable.period}</label>
                    )}
                    {mobileRow && (
                        <select
                            id="financial-mobile-period"
                            value={periodKey(mobileRow)}
                            onChange={event => setMobilePeriodKey(event.target.value)}
                            className="rounded-lg border border-gray-200 bg-white px-2.5 py-1.5 text-sm font-semibold text-gray-800 outline-none dark:border-slate-700 dark:bg-slate-800 dark:text-slate-100"
                        >
                            {displayRows.map(row => <option key={periodKey(row)} value={periodKey(row)}>{renderPeriod(row).label}</option>)}
                        </select>
                    )}
                </div>
                {shown.map((section, sectionIdx) => (
                    <React.Fragment key={`mobile-${sectionIdx}`}>
                        {section.title && <div className="border-y border-slate-100 bg-slate-50 px-3 py-2 dark:border-slate-800 dark:bg-slate-800/40">
                            <span className="text-[10px] font-bold uppercase tracking-widest text-slate-400 dark:text-slate-500">{getSectionTitle ? getSectionTitle(section.title) : section.title}</span>
                        </div>}
                        {section.rows.map((rowDef, rowIdx) => {
                            const isPct = rowDef.isPct ?? section.isPctSection ?? false;
                            return (
                                <div key={rowDef.id ?? `mobile-${sectionIdx}-${rowIdx}`} className="grid grid-cols-[minmax(0,1fr)_auto] items-center gap-3 border-b border-gray-100 px-3 py-3 dark:border-slate-800/60">
                                    <div className={cx(
                                        'min-w-0 text-sm leading-5 text-gray-700 dark:text-slate-300',
                                        rowDef.indent === undefined ? '' : { 2: 'pl-4', 4: 'pl-8' }[rowDef.indent] ?? INDENT[0],
                                    )}><LineLabel line={rowDef} onToggle={onToggle} /></div>
                                    <span className={cx(
                                        'whitespace-nowrap text-right text-sm tabular-nums text-gray-800 dark:text-slate-100',
                                        rowDef.indent === 0 ? 'font-semibold' : '',
                                    )}>{mobileRow ? getDisplayValue(mobileRow, rowDef, isPct) : '-'}</span>
                                </div>
                            );
                        })}
                    </React.Fragment>
                ))}
            </div>
            <div className="hidden md:block -mx-4">
                <div className="overflow-x-auto overscroll-x-contain">
                    <DataTable variant="financial" className="min-w-[620px] md:min-w-[900px]">
                <thead>
                    <tr>
                        <th className="sticky left-0 z-10 w-[208px] min-w-[208px] max-w-[208px] text-left md:min-w-[230px] md:max-w-none">
                            <span>{copy.metric}</span>
                            {unitLabel && <span className="ml-2 text-[10px] font-normal text-gray-400 dark:text-slate-500">{unitLabel}</span>}
                            {toggleAll && <span className="ml-3">{toggleAll}</span>}
                        </th>
                        {displayRows.map((row, i) => {
                            const { label, isForecast } = renderPeriod(row);
                            return (
                                <th key={i} className="min-w-[104px] text-right">
                                    <span className="inline-flex items-center justify-end gap-1">
                                        {label}
                                        {isForecast && (
                                            <span className="cursor-help text-gray-400" title={copy.forecast}>
                                                <svg width="11" height="11" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                                                    <circle cx="12" cy="12" r="10" /><path d="M12 16v-4" /><path d="M12 8h.01" />
                                                </svg>
                                            </span>
                                        )}
                                    </span>
                                </th>
                            );
                        })}
                    </tr>
                </thead>
                <tbody>
                    {shown.map((section, sectionIdx) => (
                        <React.Fragment key={sectionIdx}>
                            {section.title && <tr>
                                <td className="sticky left-0 z-10 w-[208px] min-w-[208px] max-w-[208px] border-y border-slate-100 bg-slate-50 dark:border-slate-800 dark:bg-[#172031] md:min-w-[230px] md:max-w-none">
                                    <span className="block text-[10px] font-bold uppercase tracking-widest text-slate-400 dark:text-slate-500">{getSectionTitle ? getSectionTitle(section.title) : section.title}</span>
                                </td>
                                {displayRows.length > 0 && (
                                    <td colSpan={displayRows.length} className="border-y border-slate-100 bg-slate-50 dark:border-slate-800 dark:bg-[#172031]" />
                                )}
                            </tr>}
                            {section.rows.map((rowDef, rowIdx) => {
                                const isPct = rowDef.isPct ?? section.isPctSection ?? false;
                                return (
                                    <tr key={rowDef.id ?? `${sectionIdx}-${rowIdx}`} className="border-b border-gray-100 dark:border-slate-800/60">
                                        <td className={cx(
                                            'sticky left-0 z-10 w-[208px] min-w-[208px] max-w-[208px] bg-white px-3 py-2.5 text-gray-700 dark:bg-[#111827] dark:text-slate-300 md:min-w-[230px] md:max-w-[360px] md:px-4',
                                            rowDef.indent === undefined ? '' : INDENT[rowDef.indent],
                                        )}>
                                            <LineLabel line={rowDef} onToggle={onToggle} />
                                        </td>
                                        {displayRows.map((row, i) => (
                                            <td key={i} className={cx(
                                                'min-w-[104px] whitespace-nowrap bg-white px-3 py-2.5 text-right tabular-nums dark:bg-[#111827] md:px-4',
                                                i === 0 ? 'text-gray-800 dark:text-slate-100' : 'text-gray-700 dark:text-slate-300',
                                                rowDef.indent === 0 ? 'font-semibold' : '',
                                            )}>
                                                {getDisplayValue(row, rowDef, isPct)}
                                            </td>
                                        ))}
                                    </tr>
                                );
                            })}
                        </React.Fragment>
                    ))}
                </tbody>
                    </DataTable>
                </div>
            </div>
            {hasMore && <div ref={endRef} aria-hidden />}
        </>
    );
}
