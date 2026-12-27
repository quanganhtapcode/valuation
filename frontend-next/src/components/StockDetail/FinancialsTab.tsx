'use client';

import { dataLang } from '@/lib/i18n/localePath';
import { TableTitle } from '@/components/ui/DataTable';
import { localizedCopy } from '@/lib/i18n/copy';
import { apiUrl } from '@/lib/api/core';
import { memo, useEffect, useMemo, useState } from 'react';
import { fetchAPI } from '@/lib/api';
import { useLanguage } from '@/contexts/LanguageContext';
import { translations } from '@/lib/i18n/translations';
import { DownloadIcon, StockTabDropdown, StockTabIconButton } from './StockTabControls';
import { KeyStatsTable, buildKeyStatsData } from './financials/KeyStatsTable';
import { SectionedTable } from './financials/SectionedTable';
import { outline } from './financials/outline';
import { SettingsPopover } from './financials/SettingsPopover';
import { isBankStock, periodSortKey } from './financials/format';
import { BANK_KEY_METRICS, NORMAL_KEY_METRICS, RATIOS_SECTIONS, RATIOS_SECTIONS_CN } from './financials/sections';
import { type DisplayMode, type DisplayUnit, type FinancialsTabProps, type LayoutRow, type ReportType } from './financials/types';

const STATEMENTS: Partial<Record<ReportType, { type: string; data: 'income' | 'balance' | 'cashflow' | 'notes' }>> = {
    income: { type: 'income', data: 'income' },
    balance: { type: 'balance', data: 'balance' },
    cashflow: { type: 'cashflow', data: 'cashflow' },
    notes: { type: 'note', data: 'notes' },
};

const NONE_OPEN: ReadonlySet<number> = new Set();

// ── Main Component ────────────────────────────────────────────────────────────

function FinancialsTab({
    symbol,
    period,
    setPeriod,
    initialOverviewData,
    onDownloadExcel,
}: FinancialsTabProps) {
    const [reportLoading, setReportLoading] = useState(false);
    const [activeTab, setActiveTab] = useState<ReportType>('ratios');
    const [layouts, setLayouts] = useState<Record<string, LayoutRow[]>>({});
    // Opened lines per statement; kept here so switching year/quarter does not fold them again.
    const [openedRows, setOpenedRows] = useState<Record<string, ReadonlySet<number>>>({});
    const [loadedNotesKey, setLoadedNotesKey] = useState<string | null>(null);
    // Initialise from parent prop; 'year' maps to 'annual', 'quarter' to 'quarterly'
    const [displayMode, setDisplayModeState] = useState<DisplayMode>(
        period === 'quarter' ? 'quarterly' : 'annual'
    );
    const [displayUnit, setDisplayUnit] = useState<DisplayUnit>('billions');
    const [overviewData, setOverviewData] = useState<any>(null);
    const [reportData, setReportData] = useState({
        income: [],
        balance: [],
        cashflow: [],
        ratios: [],
        notes: [],
    });
    // ── i18n ─────────────────────────────────────────────────────────────────

    const { lang } = useLanguage()
    const tFin = translations[lang].financials

    const TABS: { id: ReportType; label: string }[] = [
        { id: 'income',    label: tFin.tabs.income },
        { id: 'balance',   label: tFin.tabs.balance },
        { id: 'cashflow',  label: tFin.tabs.cashflow },
        { id: 'ratios',    label: tFin.tabs.ratios },
        { id: 'notes',     label: tFin.notes },
    ]

    const DISPLAY_UNITS: { id: DisplayUnit; label: string; divisor: number }[] = [
        { id: 'billions',  label: tFin.units.billions,  divisor: 1_000_000_000 },
        { id: 'trillions', label: tFin.units.trillions, divisor: 1_000_000_000_000 },
    ]

    const metricLabel = (key: string, fallback: string): string => {
        const labels = tFin.keyMetrics as Record<string, string>
        return labels[key] ?? fallback
    }

    const sectionTitle = (rawTitle: string): string => {
        const map: Record<string, keyof typeof tFin.sections> = {
            'Valuation': 'valuation',
            'Trailing Valuation': 'trailingValuation',
            'Growth Rates': 'growthRates',
            'Profitability': 'profitability',
            'Liquidity': 'liquidity',
            'Leverage': 'leverage',
            'Efficiency': 'efficiency',
        }
        const key = map[rawTitle]
        return key ? tFin.sections[key] : rawTitle
    }

    // Keep parent period in sync when user changes mode
    const setDisplayMode = (m: DisplayMode) => {
        setDisplayModeState(m);
        setPeriod?.(m === 'annual' ? 'year' : 'quarter');
    };

    // Source of truth for API calls — no longer overridden by the parent prop
    const effectivePeriod = displayMode === 'annual' ? 'year' : 'quarter';

    // ── Fetch data ────────────────────────────────────────────────────────────

    useEffect(() => {
        if (initialOverviewData) {
            queueMicrotask(() => setOverviewData(initialOverviewData));
        }
    }, [initialOverviewData]);

    // Fetch financial reports
    useEffect(() => {
        const controller = new AbortController();
        queueMicrotask(() => {
            if (!controller.signal.aborted) setReportLoading(true);
        });

        Promise.allSettled([
            fetchAPI<any>(apiUrl(`/stocks/${symbol}/financials?type=income&period=${effectivePeriod}&limit=160`), { signal: controller.signal }),
            fetchAPI<any>(apiUrl(`/stocks/${symbol}/financials?type=balance&period=${effectivePeriod}&limit=160`), { signal: controller.signal }),
            fetchAPI<any>(apiUrl(`/stocks/${symbol}/financials?type=cashflow&period=${effectivePeriod}&limit=160`), { signal: controller.signal }),
            fetchAPI<any>(apiUrl(`/stocks/${symbol}/financials?type=ratio&period=${effectivePeriod}&limit=160`), { signal: controller.signal }),
        ]).then(([income, balance, cashflow, ratio]) => {
            if (controller.signal.aborted) return;
            const unwrap = (res: PromiseSettledResult<any>) => {
                if (res.status !== 'fulfilled') return [];
                const payload = res.value;
                return Array.isArray(payload?.data) ? payload.data : (Array.isArray(payload) ? payload : []);
            };
            setReportData(prev => ({
                income: unwrap(income).sort((a: any, b: any) => periodSortKey(b) - periodSortKey(a)),
                balance: unwrap(balance).sort((a: any, b: any) => periodSortKey(b) - periodSortKey(a)),
                cashflow: unwrap(cashflow).sort((a: any, b: any) => periodSortKey(b) - periodSortKey(a)),
                ratios: unwrap(ratio).sort((a: any, b: any) => periodSortKey(b) - periodSortKey(a)),
                notes: prev.notes,
            }));
        }).catch(() => {}).finally(() => {
            if (!controller.signal.aborted) setReportLoading(false);
        });

        return () => controller.abort();
    }, [symbol, effectivePeriod]);

    // Notes are exceptionally wide (more than 1,400 possible fields), so only
    // load them when the user opens the Notes tab.
    useEffect(() => {
        if (activeTab !== 'notes') return;

        const notesKey = `${symbol}:${effectivePeriod}`;
        if (loadedNotesKey === notesKey) return;

        const controller = new AbortController();
        queueMicrotask(() => {
            if (!controller.signal.aborted) {
                setReportLoading(true);
                setReportData(prev => ({ ...prev, notes: [] }));
            }
        });

        fetchAPI<any>(apiUrl(`/stocks/${symbol}/financials?type=note&period=${effectivePeriod}&limit=160`), {
            signal: controller.signal,
        })
            .then(payload => {
                if (controller.signal.aborted) return;
                const rows = Array.isArray(payload?.data)
                    ? payload.data
                    : (Array.isArray(payload) ? payload : []);
                setReportData(prev => ({
                    ...prev,
                    notes: rows.sort((a: any, b: any) => periodSortKey(b) - periodSortKey(a)),
                }));
                setLoadedNotesKey(notesKey);
            })
            .catch(() => {})
            .finally(() => {
                if (!controller.signal.aborted) setReportLoading(false);
            });

        return () => controller.abort();
    }, [activeTab, effectivePeriod, loadedNotesKey, symbol]);

    // The statement tabs list the same lines, in the same order, as the Excel export.
    const statement = STATEMENTS[activeTab];
    const layoutKey = `${symbol}:${lang}:${activeTab}`;
    const layout = layouts[layoutKey];
    useEffect(() => {
        if (!statement || layout) return;
        const controller = new AbortController();
        fetchAPI<LayoutRow[]>(apiUrl(`/stocks/${symbol}/financials/layout?type=${statement.type}&label_lang=${dataLang(lang)}`), { signal: controller.signal })
            .then(async rows => {
                if (!Array.isArray(rows)) return [];
                if (lang !== 'cn') return rows;
                const { statementLines } = await import('@/lib/i18n/statementLines');
                return rows.map(row => ({ ...row, label: statementLines[row.label] ?? row.label }));
            })
            .then(rows => { if (!controller.signal.aborted) setLayouts(prev => ({ ...prev, [layoutKey]: rows })); })
            .catch(() => { if (!controller.signal.aborted) setLayouts(prev => ({ ...prev, [layoutKey]: [] })); });
        return () => controller.abort();
    }, [lang, layout, layoutKey, statement, symbol]);

    const opened = openedRows[layoutKey] ?? NONE_OPEN;
    const lines = useMemo(
        () => outline(layout ?? [], statement ? reportData[statement.data] : [], opened),
        [layout, opened, reportData, statement],
    );
    const allOpen = lines.all.size > 0 && [...lines.all].every(id => opened.has(id));
    const setOpened = (ids: ReadonlySet<number>) => setOpenedRows(prev => ({ ...prev, [layoutKey]: ids }));
    const toggleRow = (id: number) => {
        const next = new Set(opened);
        if (!next.delete(id)) next.add(id);
        setOpened(next);
    };

    // ── Render ────────────────────────────────────────────────────────────────

    const isBank = isBankStock(symbol, overviewData);
    const activeTabLabel = TABS.find(t => t.id === activeTab)?.label ?? 'Key Stats';
    const unitCopy = localizedCopy[lang].components_StockDetail_FinancialsTab;
    const unitLabel = displayUnit === 'billions' ? unitCopy.unitVNDBn : unitCopy.unitVNDTn;
    const divisor = DISPLAY_UNITS.find(u => u.id === displayUnit)?.divisor;
    const periodLabel = displayMode === 'annual' ? tFin.year : tFin.quarter;

    return (
        <div className="space-y-3">
            <div className="flex w-full items-center justify-between gap-2">
                <TableTitle className="shrink-0">{tFin.title}</TableTitle>
                <div className="flex min-w-0 items-center gap-1 sm:gap-2 [&>*]:shrink-0 [&>div:first-child]:min-w-0 [&>div:first-child]:shrink">
                    <StockTabDropdown label={<><span className="sm:hidden">{activeTab === 'income' ? 'I.S' : activeTabLabel}</span><span className="hidden sm:inline">{activeTabLabel}</span></>} value={activeTab} onChange={(tab) => setActiveTab(tab as ReportType)} options={TABS} ariaLabel={activeTabLabel} />
                    <StockTabDropdown label={periodLabel} value={displayMode} onChange={(mode) => setDisplayMode(mode as DisplayMode)} options={[{ id: 'annual', label: tFin.year }, { id: 'quarterly', label: tFin.quarter }]} ariaLabel={localizedCopy[lang].components_StockDetail_KeyStatsTable.period} align="right" />
                    <SettingsPopover displayUnit={displayUnit} setDisplayUnit={setDisplayUnit} units={DISPLAY_UNITS} title={tFin.displayUnit} />
                    {onDownloadExcel && <StockTabIconButton onClick={onDownloadExcel} title={tFin.downloadExcel}><DownloadIcon /></StockTabIconButton>}
                </div>
            </div>

            <div className="overflow-hidden rounded-xl border border-gray-200 bg-white px-4 py-1 dark:border-slate-800 dark:bg-[#111827]">
                {reportLoading || (statement && !layout) ? (
                    <div className="flex items-center justify-center p-12">
                        <div className="spinner" />
                    </div>
                ) : (
                    <>
                        {/* Key Stats */}
                        {activeTab === 'key_stats' && (
                            <KeyStatsTable
                                metrics={isBank ? BANK_KEY_METRICS : NORMAL_KEY_METRICS}
                                noDataLabel={tFin.noData}
                                lang={lang}
                                data={buildKeyStatsData(overviewData, reportData.income, reportData.balance, reportData.cashflow)}
                                getMetricLabel={metricLabel}
                                divisor={divisor}
                            />
                        )}

                        {/* Statements and notes */}
                        {statement && (
                            <SectionedTable
                                key={activeTab}
                                sections={[{ title: '', rows: lines.rows }]}
                                onToggle={toggleRow}
                                allOpen={allOpen}
                                onToggleAll={lines.all.size ? () => setOpened(allOpen ? NONE_OPEN : lines.all) : undefined}
                                rows={reportData[statement.data]}
                                divisor={divisor}
                                unitLabel={unitLabel}
                                showAllRows
                                lang={lang}
                            />
                        )}

                        {/* Ratios */}
                        {activeTab === 'ratios' && (
                            <SectionedTable
                                sections={lang === 'cn' ? RATIOS_SECTIONS_CN : RATIOS_SECTIONS}
                                rows={reportData.ratios}
                                getSectionTitle={sectionTitle}
                                divisor={divisor}
                                unitLabel={unitLabel}
                                lang={lang}
                            />
                        )}
                    </>
                )}
            </div>
        </div>
    );
}

// The page re-renders on every quote; this tab does not depend on it.
export default memo(FinancialsTab);
