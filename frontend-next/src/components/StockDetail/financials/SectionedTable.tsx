'use client';

import { DataTable } from '@/components/ui/DataTable';
import React, { useState } from 'react';
import { cx } from '@/lib/utils';
import { translations } from '@/lib/i18n/translations';
import { localizedCopy } from '@/lib/i18n/copy';
import { fmt, fmtPct, periodSortKey, renderPeriod } from './format';

// ── Sectioned Table Component ─────────────────────────────────────────────────

export function SectionedTable({
    sections,
    rows,
    getRowLabel,
    getSectionTitle,
    divisor,
    unitLabel,
    showAllRows = false,
    chronological = false,
    lang = 'vi',
}: {
    sections: { title: string; rows: { key: string; label: string; isTotal?: boolean; isGrandTotal?: boolean; isPct?: boolean; isMultiple?: boolean; indent?: boolean }[]; isPctSection?: boolean }[];
    rows: any[];
    getRowLabel?: (key: string, fallback: string) => string;
    getSectionTitle?: (rawTitle: string) => string;
    divisor?: number;
    unitLabel?: string;
    showAllRows?: boolean;
    chronological?: boolean;
    lang?: 'vi' | 'en';
}) {
    const copy = translations[lang].financials;
    const [mobilePeriodKey, setMobilePeriodKey] = useState('');
    if (!rows || rows.length === 0) {
        return <div className="text-center py-8 text-gray-400 text-sm">{copy.noData}</div>;
    }

    const sortedRows = [...rows].sort((a, b) => periodSortKey(b) - periodSortKey(a));
    const displayRows = chronological ? [...sortedRows].reverse() : sortedRows;
    const periodKey = (row: any) => `${row?.year ?? row?.year_report ?? ''}-${row?.quarter ?? row?.quarter_report ?? 0}`;
    const latestMobileRow = [...displayRows].sort((a, b) => periodSortKey(b) - periodSortKey(a))[0];
    const mobileRow = displayRows.find(row => periodKey(row) === mobilePeriodKey) ?? latestMobileRow ?? displayRows[0];

    const getDisplayValue = (row: any, key: string, forcePct?: boolean, forceMultiple?: boolean): string => {
        const rawValue = row[key];
        if (rawValue === null || rawValue === undefined || rawValue === '') return '-';
        const v = Number(rawValue);
        if (Number.isNaN(v)) return '-';
        if (forcePct) {
            if (Math.abs(v) < 0.0001) return '-';
            return fmtPct(v);
        }
        if (forceMultiple) {
            if (Math.abs(v) < 0.001) return showAllRows ? '0' : '-';
            return v % 1 === 0 ? v.toFixed(0) : v.toFixed(2);
        }
        if (Math.abs(v) < 0.01) return showAllRows ? '0' : '-';
        const effectiveDivisor = divisor ?? 1_000_000;
        return fmt(v / effectiveDivisor);
    };

    return (
        <>
            <div className="space-y-2 px-1 pb-1 md:hidden">
                <div className="flex items-center justify-between gap-3 px-3 pt-2">
                    <span className="text-xs text-gray-400 dark:text-slate-500">{unitLabel}</span>
                    {mobileRow && (
                        <label className="sr-only" htmlFor="financial-mobile-period">{localizedCopy[lang].components_StockDetail_KeyStatsTable.period}</label>
                    )}
                    {mobileRow && (
                        <select
                            id="financial-mobile-period"
                            value={mobilePeriodKey || periodKey(mobileRow)}
                            onChange={event => setMobilePeriodKey(event.target.value)}
                            className="rounded-lg border border-gray-200 bg-white px-2.5 py-1.5 text-sm font-semibold text-gray-800 outline-none dark:border-slate-700 dark:bg-slate-800 dark:text-slate-100"
                        >
                            {displayRows.map(row => <option key={periodKey(row)} value={periodKey(row)}>{renderPeriod(row).label}</option>)}
                        </select>
                    )}
                </div>
                {sections.map((section, sectionIdx) => (
                    <React.Fragment key={`mobile-${sectionIdx}`}>
                        <div className="border-y border-slate-100 bg-slate-50 px-3 py-2 dark:border-slate-800 dark:bg-slate-800/40">
                            <span className="text-[10px] font-bold uppercase tracking-widest text-slate-400 dark:text-slate-500">{getSectionTitle ? getSectionTitle(section.title) : section.title}</span>
                        </div>
                        {section.rows.map((rowDef, rowIdx) => {
                            const isMultiple = rowDef.isMultiple ?? false;
                            const hasData = displayRows.some(row => {
                                const value = row[rowDef.key];
                                return value !== null && value !== undefined && value !== '' && Math.abs(Number(value)) > (isMultiple ? 0.001 : 0.01);
                            });
                            if (!hasData && !showAllRows) return null;
                            const isTotal = rowDef.isTotal ?? false;
                            const isGrandTotal = rowDef.isGrandTotal ?? false;
                            const isIndented = rowDef.indent ?? false;
                            const isPct = rowDef.isPct ?? section.isPctSection ?? false;
                            const label = getRowLabel ? getRowLabel(rowDef.key, rowDef.label) : rowDef.label;
                            return (
                                <div key={`mobile-${sectionIdx}-${rowIdx}`} className={cx(
                                    'grid grid-cols-[minmax(0,1fr)_auto] items-center gap-3 border-b border-gray-100 px-3 py-3 dark:border-slate-800/60',
                                    isGrandTotal || isTotal ? 'bg-slate-50 dark:bg-slate-800/50' : '',
                                )}>
                                    <span className={cx(
                                        'min-w-0 text-sm leading-5 text-gray-700 dark:text-slate-300',
                                        isTotal || isGrandTotal ? 'font-semibold text-gray-900 dark:text-white' : '',
                                        isIndented ? 'pl-4 italic text-gray-500 dark:text-slate-400' : '',
                                    )}>{label}</span>
                                    <span className={cx(
                                        'whitespace-nowrap text-right text-sm tabular-nums text-gray-800 dark:text-slate-100',
                                        isTotal || isGrandTotal ? 'font-semibold' : '',
                                    )}>{mobileRow ? getDisplayValue(mobileRow, rowDef.key, isPct, isMultiple) : '-'}</span>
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
                    {sections.map((section, sectionIdx) => (
                        <React.Fragment key={sectionIdx}>
                            <tr>
                                <td className="sticky left-0 z-10 w-[208px] min-w-[208px] max-w-[208px] border-y border-slate-100 bg-slate-50 dark:border-slate-800 dark:bg-[#172031] md:min-w-[230px] md:max-w-none">
                                    <span className="block text-[10px] font-bold uppercase tracking-widest text-slate-400 dark:text-slate-500">{getSectionTitle ? getSectionTitle(section.title) : section.title}</span>
                                </td>
                                {displayRows.length > 0 && (
                                    <td colSpan={displayRows.length} className="border-y border-slate-100 bg-slate-50 dark:border-slate-800 dark:bg-[#172031]" />
                                )}
                            </tr>
                            {section.rows.map((rowDef, rowIdx) => {
                                const isMultipleRow = (rowDef as any).isMultiple ?? false;
                                const hasData = displayRows.some(r => {
                                    const v = Number(r[rowDef.key]);
                                    return !Number.isNaN(v) && Math.abs(v) > (isMultipleRow ? 0.001 : 0.01);
                                });
                                if (!hasData && !showAllRows) return null;

                                const isGrandTotal = rowDef.isGrandTotal ?? false;
                                const isTotal = rowDef.isTotal ?? false;
                                const isPct = rowDef.isPct ?? section.isPctSection ?? false;
                                const isMultiple = (rowDef as any).isMultiple ?? false;
                                const isIndented = rowDef.indent ?? false;

                                // Sticky labels must fully cover period values scrolling underneath.
                                const bgClass = isGrandTotal || isTotal
                                    ? 'bg-slate-50 dark:bg-[#182132]'
                                    : isIndented
                                        ? 'bg-gray-50 dark:bg-[#151d2d]'
                                        : 'bg-white dark:bg-[#111827]';

                                const label = getRowLabel ? getRowLabel(rowDef.key, rowDef.label) : rowDef.label;

                                return (
                                    <tr
                                        key={`${sectionIdx}-${rowIdx}`}
                                        className={cx(
                                            'border-b border-gray-100 dark:border-slate-800/60',
                                            isGrandTotal ? 'border-t border-slate-300 dark:border-slate-600' : '',
                                        )}
                                    >
                                        <td className={cx(
                                            'sticky left-0 z-10 w-[208px] min-w-[208px] max-w-[208px] px-3 py-2.5 md:min-w-[230px] md:max-w-none md:px-4',
                                            bgClass,
                                            isGrandTotal ? 'font-semibold text-gray-900 dark:text-white' : '',
                                            isTotal ? 'font-medium text-gray-800 dark:text-slate-100' : '',
                                            !isTotal && !isGrandTotal ? 'text-gray-700 dark:text-slate-300' : '',
                                            isIndented ? '!pl-8 italic text-gray-500 dark:text-slate-400' : '',
                                        )}>
                                            <span className="block truncate md:whitespace-nowrap" title={label}>{label}</span>
                                        </td>
                                        {displayRows.map((row, i) => (
                                            <td key={i} className={cx(
                                                'min-w-[104px] px-3 py-2.5 text-right tabular-nums whitespace-nowrap md:px-4',
                                                bgClass,
                                                isGrandTotal ? 'font-semibold text-gray-900 dark:text-white' : i === 0 ? 'text-gray-800 dark:text-slate-100' : 'text-gray-700 dark:text-slate-300',
                                            )}>
                                                {getDisplayValue(row, rowDef.key, isPct, isMultiple)}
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
        </>
    );
}
