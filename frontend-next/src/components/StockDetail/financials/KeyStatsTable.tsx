'use client';

import React from 'react';
import { formatNumber } from '@/lib/api';
import { cx } from '@/lib/utils';
import { fmt, fmtPct } from './format';
import { NORMAL_KEY_METRICS } from './sections';
import { localizedCopy } from '@/lib/i18n/copy';
import type { Lang } from '@/lib/i18n/translations';

// ── Build Key Stats Data ──────────────────────────────────────────────────────
// Merges overviewData (ratios/price) with derived values from the latest
// income / balance / cashflow rows. Keys prefixed with _ are computed here.

export function buildKeyStatsData(
    overviewData: any,
    income: any[],
    balance: any[],
    cashflow: any[],
): Record<string, number | null> {
    const inc = income[0] ?? {};
    const bal = balance[0] ?? {};
    const cf  = cashflow[0] ?? {};

    const n = (v: any) => { const x = Number(v); return Number.isFinite(x) ? x : null; };

    const cash       = n(bal.bsa2);
    const stDebt     = n(bal.bsa56) ?? 0;
    const ltDebt     = n(bal.bsa71) ?? 0;
    const totalDebt  = stDebt + ltDebt || null;
    const marketCap  = n(overviewData?.market_cap);
    const ev         = (marketCap != null && cash != null && totalDebt != null)
                       ? marketCap - cash + totalDebt : null;

    // Revenue: prefer net sales (isa3), fallback to total sales (isa1)
    const revenue    = n(inc.isa3) ?? n(inc.isa1);
    const grossProfit= n(inc.isa5);
    const netIncome  = n(inc.isa22) ?? n(inc.isa20);
    const opCF       = n(cf.cfa17);
    const capex      = n(cf.cfa18); // usually negative
    const fcf        = (opCF != null && capex != null) ? opCF + capex : null;

    return {
        ...overviewData,
        _cash:             cash,
        _total_debt:       totalDebt,
        _enterprise_value: ev,
        _revenue:          revenue,
        _gross_profit:     grossProfit,
        _net_income:       netIncome,
        _operating_cf:     opCF,
        _capex:            capex,
        _free_cash_flow:   fcf,
    };
}

// ── Key Stats Table ───────────────────────────────────────────────────────────

export function KeyStatsTable({
    metrics,
    data,
    getMetricLabel,
    divisor,
    noDataLabel,
    lang,
}: {
    metrics: typeof NORMAL_KEY_METRICS;
    data: Record<string, any>;
    getMetricLabel?: (key: string, fallback: string) => string;
    divisor?: number;
    noDataLabel: string;
    lang: Lang;
}) {
    if (!data) {
        return <div className="text-center py-8 text-gray-400 text-sm">{noDataLabel}</div>;
    }

    const effectiveDivisor = divisor ?? 1_000_000_000;

    const getValue = (key: string, isPct?: boolean, isMultiple?: boolean): string => {
        const v = Number(data[key]);
        if (Number.isNaN(v) || !Number.isFinite(v) || Math.abs(v) < 0.001) return '-';
        if (isPct) return fmtPct(v);
        if (isMultiple) {
            // Ratios, multiples, and per-share amounts: display raw without unit divisor
            return v % 1 === 0
                ? formatNumber(v, { maximumFractionDigits: 0 })
                : v.toFixed(2);
        }
        return fmt(v / effectiveDivisor);
    };

    const sectionIds = Array.from(new Set(metrics.map(m => m.section)));
    const copy = localizedCopy[lang].components_StockDetail_KeyStatsTable;
    const sectionLabels: Record<string, string> = copy.sections;

    return (
        <div>
            <div className="flex items-center border-b border-gray-100 dark:border-slate-800 pb-2.5">
                <span className="text-[12px] font-medium text-gray-400 dark:text-slate-500 flex-1">{copy.metric}</span>
                <span className="text-[12px] font-medium text-gray-400 dark:text-slate-500">{copy.value}</span>
            </div>
            {sectionIds.map(sectionId => {
                const sectionMetrics = metrics.filter(m => m.section === sectionId);
                if (sectionMetrics.length === 0) return null;

                return (
                    <React.Fragment key={sectionId}>
                        <div className="pt-4 pb-1.5">
                            <span className="text-[10px] font-bold text-slate-400 dark:text-slate-500 uppercase tracking-widest">
                                {sectionLabels[sectionId]}
                            </span>
                        </div>
                        {sectionMetrics.map((metric) => {
                            const value = getValue(metric.key, metric.isPct, (metric as { isMultiple?: boolean }).isMultiple);
                            const isIndented = metric.indent ?? false;
                            return (
                                <div
                                    key={metric.key}
                                    className={cx(
                                        'flex items-center justify-between border-b border-gray-100 dark:border-slate-800/60 py-2.5 -mx-4 px-4',
                                        isIndented ? 'bg-gray-50 dark:bg-slate-800/40' : '',
                                    )}
                                >
                                    <span className={cx(
                                        'text-[13px]',
                                        isIndented
                                            ? 'pl-4 italic text-gray-500 dark:text-slate-400'
                                            : 'text-gray-700 dark:text-slate-300',
                                    )}>
                                        {getMetricLabel ? getMetricLabel(metric.key, metric.label) : metric.label}
                                    </span>
                                    <span className={cx(
                                        'text-[13px] tabular-nums',
                                        value === '-' ? 'text-gray-300 dark:text-slate-600' : 'text-gray-800 dark:text-slate-100 font-medium',
                                    )}>
                                        {value}
                                    </span>
                                </div>
                            );
                        })}
                    </React.Fragment>
                );
            })}
        </div>
    );
}
