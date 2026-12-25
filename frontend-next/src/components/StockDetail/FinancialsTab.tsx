'use client';

import { TableTitle } from '@/components/ui/DataTable';
import { localizedCopy } from '@/lib/i18n/copy';
import { apiUrl } from '@/lib/api/core';
import { useEffect, useState } from 'react';
import { fetchAPI } from '@/lib/api';
import { useLanguage } from '@/contexts/LanguageContext';
import { translations } from '@/lib/i18n/translations';
import { getFieldCodes } from '@/lib/stock/fieldCodes';
import { DownloadIcon, StockTabDropdown, StockTabIconButton } from './StockTabControls';
import { KeyStatsTable, buildKeyStatsData } from './financials/KeyStatsTable';
import { SectionedTable } from './financials/SectionedTable';
import { specialNotes } from './financials/notes';
import { SettingsPopover } from './financials/SettingsPopover';
import { isBankStock, periodSortKey } from './financials/format';
import { BALANCE_SECTIONS, BANK_BALANCE_SECTIONS, BANK_CASHFLOW_SECTIONS, BANK_INCOME_SECTIONS, BANK_KEY_METRICS, BANK_NOTES_SECTIONS, CASHFLOW_SECTIONS, INCOME_SECTIONS, NORMAL_KEY_METRICS, NORMAL_NOTES_SECTIONS, NOTE_LABELS_EN, RATIOS_SECTIONS } from './financials/sections';
import { type DisplayMode, type DisplayUnit, type FinancialsTabProps, type ReportType } from './financials/types';

// ── Main Component ────────────────────────────────────────────────────────────

export default function FinancialsTab({
    symbol,
    period,
    setPeriod,
    initialOverviewData,
    onDownloadExcel,
}: FinancialsTabProps) {
    const [reportLoading, setReportLoading] = useState(false);
    const [activeTab, setActiveTab] = useState<ReportType>('ratios');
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

    const [fieldMap, setFieldMap] = useState<Record<string, { vi: string; en: string }>>({})

    useEffect(() => {
        getFieldCodes().then(setFieldMap)
    }, [])

    const rowLabel = (key: string, fallback: string): string => {
        if (lang === 'en' && NOTE_LABELS_EN[key]) return NOTE_LABELS_EN[key]
        const entry = fieldMap[key]
        if (!entry) return fallback
        return lang === "vi" ? entry.vi : entry.en
    }

    const metricLabel = (key: string, fallback: string): string => {
        const labels = tFin.keyMetrics as Record<string, string>
        return labels[key] ?? fallback
    }

    const sectionTitle = (rawTitle: string): string => {
        const map: Record<string, keyof typeof tFin.sections> = {
            'Báo cáo kết quả kinh doanh': 'incomeStatement',
            'Income Statement': 'incomeStatement',
            'Kết quả kinh doanh ngân hàng': 'bankIncome',
            'Bank Income Statement': 'bankIncome',
            'Lợi nhuận': 'bankProfit',
            'Profit': 'bankProfit',
            'Margins': 'margins',
            'Biên lợi nhuận': 'margins',
            'Assets': 'assets',
            'Tài sản': 'assets',
            'Liabilities': 'liabilities',
            'Nợ phải trả': 'liabilities',
            'Equity': 'equity',
            'Vốn chủ sở hữu': 'equity',
            'Operating Activities': 'operatingActivities',
            'Hoạt động kinh doanh': 'operatingActivities',
            'Investing Activities': 'investingActivities',
            'Hoạt động đầu tư': 'investingActivities',
            'Financing Activities': 'financingActivities',
            'Hoạt động tài chính': 'financingActivities',
            'Summary': 'summary',
            'Tóm tắt': 'summary',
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

    const notesSectionTitle = (rawTitle: string): string => {
        if (lang === 'vi') return rawTitle
        const labels: Record<string, string> = {
            'Hàng tồn kho': 'Inventories',
            'Cơ cấu doanh thu': 'Revenue breakdown',
            'Chi phí sản xuất theo yếu tố': 'Cost of goods manufactured by factors',
            'Doanh thu tài chính': 'Financial income',
            'Chi phí tài chính': 'Financial expenses',
            'Vay dài hạn': 'Long-term borrowings',
            'Phân loại cho vay theo chất lượng nợ': 'Loan classification by credit quality',
            'Phân loại cho vay theo kỳ hạn': 'Loan classification by tenor',
            'Phân loại tiền gửi khách hàng': 'Customer deposit classification',
            'Thu nhập lãi': 'Interest income',
            'Chi phí lãi': 'Interest expense',
        }
        return labels[rawTitle] ?? rawTitle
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

    // ── Render ────────────────────────────────────────────────────────────────

    const isBank = isBankStock(symbol, overviewData);
    const activeTabLabel = TABS.find(t => t.id === activeTab)?.label ?? 'Key Stats';
    const unitCopy = localizedCopy[lang].components_StockDetail_FinancialsTab;
    const unitLabel = displayUnit === 'billions' ? unitCopy.unitVNDBn : unitCopy.unitVNDTn;
    const notes = specialNotes(reportData.notes, lang);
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
                {reportLoading ? (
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
                                divisor={DISPLAY_UNITS.find(u => u.id === displayUnit)?.divisor}
                            />
                        )}

                        {/* Income Statement */}
                        {activeTab === 'income' && (
                            <SectionedTable
                                sections={isBank ? BANK_INCOME_SECTIONS : INCOME_SECTIONS}
                                rows={reportData.income}
                                getRowLabel={rowLabel}
                                getSectionTitle={sectionTitle}
                                divisor={DISPLAY_UNITS.find(u => u.id === displayUnit)?.divisor}
                                unitLabel={unitLabel}
                                showAllRows={isBank}
                                chronological={isBank && displayMode === 'annual'}
                                lang={lang}
                            />
                        )}

                        {/* Balance Sheet */}
                        {activeTab === 'balance' && (
                            <SectionedTable
                                sections={isBank ? BANK_BALANCE_SECTIONS : BALANCE_SECTIONS}
                                rows={reportData.balance}
                                getRowLabel={rowLabel}
                                getSectionTitle={sectionTitle}
                                divisor={DISPLAY_UNITS.find(u => u.id === displayUnit)?.divisor}
                                unitLabel={unitLabel}
                                lang={lang}
                            />
                        )}

                        {/* Cash Flow */}
                        {activeTab === 'cashflow' && (
                            <SectionedTable
                                sections={isBank ? BANK_CASHFLOW_SECTIONS : CASHFLOW_SECTIONS}
                                rows={reportData.cashflow}
                                getRowLabel={rowLabel}
                                getSectionTitle={sectionTitle}
                                divisor={DISPLAY_UNITS.find(u => u.id === displayUnit)?.divisor}
                                unitLabel={unitLabel}
                                lang={lang}
                            />
                        )}

                        {/* Ratios */}
                        {activeTab === 'ratios' && (
                            <SectionedTable
                                sections={RATIOS_SECTIONS}
                                rows={reportData.ratios}
                                getRowLabel={rowLabel}
                                getSectionTitle={sectionTitle}
                                divisor={DISPLAY_UNITS.find(u => u.id === displayUnit)?.divisor}
                                unitLabel={unitLabel}
                                lang={lang}
                            />
                        )}

                        {/* Notes (Thuyết minh) */}
                        {activeTab === 'notes' && (
                            <SectionedTable
                                sections={notes ?? (isBank ? BANK_NOTES_SECTIONS : NORMAL_NOTES_SECTIONS)}
                                rows={reportData.notes}
                                getRowLabel={notes ? undefined : rowLabel}
                                getSectionTitle={notes ? undefined : notesSectionTitle}
                                divisor={DISPLAY_UNITS.find(u => u.id === displayUnit)?.divisor}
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
