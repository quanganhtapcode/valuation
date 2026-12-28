'use client';

import { DataTable, TableTitle } from '@/components/ui/DataTable';
import React, { useState, useEffect, useCallback, useMemo, useRef } from 'react';
import { formatNumber } from '@/lib/api';
import { calculateValuation } from '@/lib/api/stock';
import { isModelAvailable, reconcileModelSelection, verdictOf, weightedValuation, type ModelKey } from '@/lib/stock/valuationModels';
import type { ReportFormat } from '@/lib/stock/report';
import { RiDownloadLine, RiRefreshLine } from '@remixicon/react';
import type { ValuationResult } from '@/lib/types';
import { useLanguage } from '@/contexts/LanguageContext';
import { localizedCopy } from '@/lib/i18n/copy';
import { translations } from '@/lib/i18n/translations';

function classNames(...classes: Array<string | false | undefined | null>) {
    return classes.filter(Boolean).join(' ');
}

interface ValuationTabProps {
    symbol: string;
    currentPrice: number;
    isBank?: boolean;
}

const fmt = (v: number) => (v > 0 ? formatNumber(Math.round(v)) : '—');
const pct = (v: number) => (v > 0 ? '+' : '') + v.toFixed(1) + '%';

const cardClass = 'rounded-xl border border-slate-200 bg-white dark:border-slate-800 dark:bg-slate-900';
const mutedClass = 'text-slate-500 dark:text-slate-400';
const secondaryButton = 'inline-flex items-center justify-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3 py-2 text-[13px] font-medium text-slate-700 transition-colors hover:bg-slate-50 disabled:cursor-not-allowed disabled:opacity-50 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200 dark:hover:bg-slate-700';

const toneClass = (value: number) => value >= 0 ? 'text-emerald-600 dark:text-emerald-400' : 'text-rose-600 dark:text-rose-400';

function Upside({ value }: { value: number }) {
    return <span className={`font-semibold tabular-nums ${toneClass(value)}`}>{pct(value)}</span>;
}

function Notice({ tone = 'amber', title, children }: { tone?: 'amber' | 'rose'; title: string; children: React.ReactNode }) {
    return (
        <p role="status" className={classNames('rounded-lg border px-3 py-2 text-sm', tone === 'rose'
            ? 'border-rose-200 bg-rose-50 text-rose-800 dark:border-rose-900 dark:bg-rose-950/40 dark:text-rose-200'
            : 'border-amber-200 bg-amber-50 text-amber-800 dark:border-amber-900 dark:bg-amber-950/40 dark:text-amber-200')}>
            <strong className="font-semibold">{title}.</strong> {children}
        </p>
    );
}

const ValuationTab: React.FC<ValuationTabProps> = ({ symbol, currentPrice, isBank }) => {
    const { lang } = useLanguage();
    const copy = translations[lang].detail.valuationTab;
    const text = localizedCopy[lang].components_StockDetail_ValuationTab;
    const [loading, setLoading] = useState(false);
    const [exporting, setExporting] = useState<ReportFormat | null>(null);
    const [exportFailed, setExportFailed] = useState(false);
    const [errorMessage, setErrorMessage] = useState('');
    const [inputsChanged, setInputsChanged] = useState(false);
    const activeRequest = useRef<AbortController | null>(null);
    const calculatedInputs = useRef<Record<string, unknown>>({});
    const editVersion = useRef(0);
    const customSelection = useRef(false);
    useEffect(() => () => activeRequest.current?.abort(), []);
    const [result, setResult] = useState<ValuationResult | null>(null);
    const [editedPrice, setManualPrice] = useState<number>(0);
    const [userEditedPrice, setUserEditedPrice] = useState<boolean>(false);
    const manualPrice = userEditedPrice ? editedPrice : Math.round(currentPrice * 100) / 100 || 0;
    const [userCustomizedModels, setUserCustomizedModels] = useState(false);
    const [userEditedGrowth, setUserEditedGrowth] = useState(false);

    const defaultAssumptions = {
        revenueGrowth: 0,
        terminalGrowth: 3,
        wacc: 0,
        requiredReturn: 0,
        taxRate: 20,
        projectionYears: 5,
    };

    const [assumptions, setAssumptions] = useState(defaultAssumptions);

    const initModels = useCallback(() => ({
        fcfe: { id: 'fcfe', name: 'FCFE', enabled: !isBank, weight: isBank ? 0 : 15 },
        fcff: { id: 'fcff', name: 'FCFF', enabled: !isBank, weight: isBank ? 0 : 15 },
        justified_pe: { id: 'justified_pe', name: 'P/E', enabled: true, weight: isBank ? 40 : 25 },
        justified_pb: { id: 'justified_pb', name: 'P/B', enabled: true, weight: isBank ? 40 : 25 },
        graham: { id: 'graham', name: 'Graham', enabled: !isBank, weight: isBank ? 0 : 15 },
    }), [isBank]);

    const [models, setModels] = useState(initModels);

    const handleAssumptionChange = (key: string, value: string) => {
        editVersion.current++;
        setInputsChanged(true);
        if (key === 'price') {
            setManualPrice(parseFloat(value) || 0);
            setUserEditedPrice(true);
            return;
        }
        if (key === 'revenueGrowth') setUserEditedGrowth(true);
        setAssumptions(prev => ({ ...prev, [key]: parseFloat(value) || 0 }));
    };

    const toggleModel = (key: ModelKey) => {
        if (!isModelAvailable(key, result, isBank) || loading) return;
        customSelection.current = true;
        setUserCustomizedModels(true);
        setModels(prev => {
            const targetModel = prev[key as keyof typeof models];
            const newModels = {
                ...prev,
                [key]: {
                    ...targetModel,
                    enabled: !targetModel.enabled,
                },
            };

            const enabledCount = Object.values(newModels).filter(m => m.enabled).length;
            const weight = enabledCount > 0 ? 100 / enabledCount : 0;

            Object.keys(newModels).forEach(k => {
                const m = newModels[k as keyof typeof models];
                if (m.enabled) {
                    newModels[k as keyof typeof models] = { ...m, weight: weight };
                } else {
                    newModels[k as keyof typeof models] = { ...m, weight: 0 };
                }
            });

            return newModels;
        });
    };

    const getModelWeights = useCallback(() => ({
        fcfe: models.fcfe.enabled ? models.fcfe.weight : 0,
        fcff: models.fcff.enabled ? models.fcff.weight : 0,
        justified_pe: models.justified_pe.enabled ? models.justified_pe.weight : 0,
        justified_pb: models.justified_pb.enabled ? models.justified_pb.weight : 0,
        graham: models.graham.enabled ? models.graham.weight : 0,
    }), [models]);

    const handleDownload = async (format: ReportFormat) => {
        if (!result || inputsChanged) return;
        setExporting(format);
        setExportFailed(false);
        try {
            const inputs = { ...calculatedInputs.current, currentPrice: userEditedPrice ? manualPrice : undefined };
            const weights = getModelWeights();
            const { downloadReport } = await import('@/lib/stock/report');
            await downloadReport(format, symbol, lang, inputs, userCustomizedModels ? weights : undefined);
        } catch (error) {
            console.error('Report download failed:', error);
            setExportFailed(true);
        } finally {
            setExporting(null);
        }
    };

    const handleCalculate = async (reset = false) => {
        activeRequest.current?.abort();
        const controller = new AbortController();
        activeRequest.current = controller;
        const version = editVersion.current;
        setLoading(true);
        setErrorMessage('');
        try {
            const inputs = {
                ...(reset ? defaultAssumptions : assumptions),
                revenueGrowth: !reset && userEditedGrowth ? assumptions.revenueGrowth : undefined,
                ...(!reset && userCustomizedModels ? { modelWeights: getModelWeights(), useCustomWeights: true } : {}),
                currentPrice: reset ? currentPrice : manualPrice,
                includeComparableLists: true,
                comparableListLimit: 30,
                includeQuality: true,
            };
            const data = await calculateValuation(symbol, inputs, controller.signal);
            if (controller.signal.aborted || activeRequest.current !== controller) return;
            if (!data?.success) {
                setErrorMessage(copy.calculationError);
                return;
            }
            calculatedInputs.current = inputs;
            setResult(data);
            setModels(prev => reconcileModelSelection(prev, data, customSelection.current));
            if (version === editVersion.current) {
                setInputsChanged(false);
                setAssumptions(prev => ({
                    ...prev,
                    wacc: data.fcff_details?.discount_rate != null ? Number(data.fcff_details.discount_rate) * 100 : prev.wacc,
                    requiredReturn: data.fcfe_details?.discount_rate != null ? Number(data.fcfe_details.discount_rate) * 100 : prev.requiredReturn,
                    revenueGrowth: data.inputs?.growth_used ?? prev.revenueGrowth,
                }));
            }
        } catch (error) {
            if (!controller.signal.aborted) setErrorMessage(error instanceof Error ? error.message : copy.calculationError);
        } finally {
            if (activeRequest.current === controller && !controller.signal.aborted) setLoading(false);
        }
    };

    useEffect(() => {
        if (!symbol || manualPrice <= 0 || result || loading || errorMessage) return;
        // Cancel the pending launch if the inputs change before the request starts.
        const timer = window.setTimeout(() => { void handleCalculate(); }, 0);
        return () => window.clearTimeout(timer);
    }, [symbol, manualPrice, result]); // eslint-disable-line react-hooks/exhaustive-deps

    const getUpside = (target: number) => {
        if (!manualPrice || !target) return 0;
        return ((target - manualPrice) / manualPrice) * 100;
    };

    const weightedAvg = useMemo(() => weightedValuation(result?.valuations, getModelWeights()), [result, getModelWeights]);

    const finalUpside = getUpside(weightedAvg);

    const calc = result?.export?.calculation;
    const pe = calc?.justified_pe as { eps_metric_label: string; eps_metric_used: number; pe_used: number } | undefined;
    const pb = calc?.justified_pb as { bvps: number; pb_used: number; bvps_ntm?: number } | undefined;
    const ev = result?.inputs?.ev_ebitda_check as { multiple: number; value: number } | undefined;
    const ratios = result?.inputs?.ratio_history as {
        start?: string; end?: string; pe?: { median?: number }; pb?: { median?: number };
    } | undefined;
    const labels = {
        vi: { reference: 'Tham khảo, trọng số 0%', cycle: 'EPS giữa chu kỳ', mix: 'EPS chu kỳ và dự phóng', history: 'Trung vị lịch sử', proxy: 'EPS NTM ước tính' },
        en: { reference: 'Reference only, 0% weight', cycle: 'Mid-cycle EPS', mix: 'Cycle and forecast EPS', history: 'Historical median', proxy: 'Estimated NTM EPS' },
        cn: { reference: '仅供参考，权重 0%', cycle: '周期中值 EPS', mix: '周期与预测 EPS', history: '历史中位数', proxy: '估算 NTM EPS' },
    }[lang];
    const epsName = pe?.eps_metric_label === 'eps_mid_cycle' ? labels.cycle
        : pe?.eps_metric_label === 'eps_cycle_ntm' ? labels.mix
            : (pe?.eps_metric_label === 'eps_ntm_proxy' || pe?.eps_metric_label === 'eps_ntm_partial') ? labels.proxy
                : pe?.eps_metric_label === 'eps_ttm' ? 'EPS TTM' : 'EPS NTM';
    const times = (v?: number) => v && v > 0 ? v.toFixed(2) + '×' : '—';
    const scenarios = result?.scenarios || null;

    const calcScenarioWeightedAvg = (scenario: NonNullable<ValuationResult['scenarios']>['base']) =>
        weightedValuation(scenario?.valuations, getModelWeights(), true);

    const scenarioRows = scenarios
        ? [
            { key: 'bear', label: text.bear, data: scenarios.bear },
            { key: 'base', label: text.base, data: scenarios.base },
            { key: 'bull', label: text.bull, data: scenarios.bull },
        ]
        : [];

    const handleReset = () => {
        setAssumptions(defaultAssumptions);
        setUserEditedGrowth(false);
        setManualPrice(Math.round(currentPrice * 100) / 100 || 0);
        setUserEditedPrice(false);
        setUserCustomizedModels(false);
        customSelection.current = false;
        setModels(initModels());
        setInputsChanged(true);
        void handleCalculate(true);
    };

    const valuationPolicy = result?.inputs?.valuation_policy as {
        archetype?: string;
        market_cap_tier?: string;
        icb_size_bucket?: string;
        is_icb_leader?: boolean;
        icb_rank?: number | null;
        icb_cohort_count?: number;
    } | undefined;
    const newsOverlay = result?.news_overlay;
    const businessTypeLabel: Record<string, string> = copy.businessTypes;
    const businessType = businessTypeLabel[valuationPolicy?.archetype || 'general'] || businessTypeLabel.general;
    const industryPosition = valuationPolicy?.is_icb_leader
        ? copy.leaderPosition
        : copy.peerPosition;
    const newsScore = Number(newsOverlay?.weighted_score ?? 5);
    const newsTone = newsScore >= 7.5
        ? copy.positive
        : newsScore >= 5.5
            ? copy.slightlyPositive
            : newsScore > 4.5
                ? copy.neutral
                : newsScore > 2.5
                    ? copy.negative
                    : copy.stronglyNegative;
    const growthSuggestion = result?.inputs?.growth_suggestion as {
        used?: number; analyst_profit_growth?: number; historical_used?: number;
    } | undefined;

    const verdict = verdictOf(weightedAvg, manualPrice);
    const recommendation = verdict ? copy[verdict] : copy.noData;
    const recommendationTone = !verdict ? mutedClass
        : verdict === 'sell' ? 'text-rose-600 dark:text-rose-400' : verdict === 'hold' ? 'text-amber-600 dark:text-amber-400' : 'text-emerald-600 dark:text-emerald-400';
    const limitedModels = result?.model_diagnostics
        && Object.values(result.model_diagnostics).some(model => model && (!model.applicable || model.notes.length > 0));
    const capm = result?.wacc_suggestion && !result.wacc_suggestion.is_fallback ? result.wacc_suggestion : null;

    const fields = [
        { key: 'price', label: copy.currentPrice, value: manualPrice },
        { key: 'requiredReturn', label: copy.requiredReturn, value: assumptions.requiredReturn },
        { key: 'wacc', label: copy.discountRate, value: assumptions.wacc },
        { key: 'revenueGrowth', label: copy.cashflowGrowth, value: assumptions.revenueGrowth },
        { key: 'terminalGrowth', label: copy.terminalGrowth, value: assumptions.terminalGrowth },
        { key: 'taxRate', label: copy.taxRate, value: assumptions.taxRate },
    ];

    return (
        <div className="space-y-4 pb-8">
            <div className="flex items-center justify-between gap-3">
                <TableTitle>{copy.title}</TableTitle>
                <div className="flex gap-2">
                    {(['pdf', 'excel'] as const).map(format => (
                        <button key={format} type="button" onClick={() => void handleDownload(format)} disabled={loading || exporting !== null || inputsChanged || !result} aria-busy={exporting === format} aria-label={text[format]} title={text[format]} className={secondaryButton}>
                            {exporting === format ? <RiRefreshLine aria-hidden="true" className="size-4 animate-spin motion-reduce:animate-none" /> : <RiDownloadLine aria-hidden="true" className="size-4" />}{format === 'pdf' ? 'PDF' : 'Excel'}
                        </button>
                    ))}
                </div>
            </div>

            {errorMessage && <Notice tone="rose" title={copy.calculationFailed}>{errorMessage}</Notice>}
            {exportFailed && <Notice tone="rose" title={text.exportFailed}>{text.exportRetry}</Notice>}
            {result?.model_coverage?.low ? <Notice title={copy.lowCoverageTitle}>{copy.lowCoverageHint}</Notice>
                : result?.model_coverage?.wide_spread && <Notice title={copy.wideSpreadTitle}>{copy.wideSpreadHint}</Notice>}

            {!result && loading && <div aria-busy="true" className="h-48 animate-pulse rounded-xl bg-slate-100 motion-reduce:animate-none dark:bg-slate-800" />}

            {result && (
                <section aria-label={copy.intrinsicProjected} className={`${cardClass} ${inputsChanged ? 'opacity-60' : ''}`}>
                    <div className="grid grid-cols-2 gap-4 p-4 sm:grid-cols-4 sm:p-5">
                        <div className="col-span-2">
                            <p className={`text-sm ${mutedClass}`}>{copy.intrinsicProjected}</p>
                            <p className="mt-1 flex flex-wrap items-baseline gap-x-3">
                                <span className="text-3xl font-bold tabular-nums text-slate-950 dark:text-white sm:text-4xl">{fmt(weightedAvg)}</span>
                                {weightedAvg > 0 && <span className="text-lg"><Upside value={finalUpside} /></span>}
                            </p>
                        </div>
                        <div>
                            <p className={`text-sm ${mutedClass}`}>{copy.recommendation}</p>
                            <p className={`mt-1 text-lg font-bold ${recommendationTone}`}>{recommendation}</p>
                        </div>
                        {result.target_price ? (
                            <div>
                                <p className={`text-sm ${mutedClass}`}>{copy.targetPrice}</p>
                                <p className="mt-1 text-lg font-bold tabular-nums text-slate-900 dark:text-slate-100">
                                    {fmt(result.target_price)} <span className="text-sm"><Upside value={getUpside(result.target_price)} /></span>
                                </p>
                            </div>
                        ) : null}
                    </div>
                    {scenarioRows.length > 0 && (
                        <dl className="grid grid-cols-3 divide-x divide-slate-100 border-t border-slate-100 dark:divide-slate-800 dark:border-slate-800">
                            {scenarioRows.map(row => {
                                const value = calcScenarioWeightedAvg(row.data);
                                return (
                                    <div key={row.key} className="px-3 py-3 sm:px-5">
                                        <dt className={`text-xs ${mutedClass}`}>{row.label}</dt>
                                        <dd className="mt-0.5 flex flex-wrap items-baseline gap-x-2 font-semibold tabular-nums text-slate-900 dark:text-slate-100">
                                            {fmt(value)}{value > 0 && <span className="text-xs"><Upside value={getUpside(value)} /></span>}
                                        </dd>
                                        <dd className={`mt-0.5 hidden text-xs sm:block ${mutedClass}`}>
                                            {text.growth} {(Number(row.data?.assumptions?.growth || 0) * 100).toFixed(1)}% · Ke {(Number(row.data?.assumptions?.required_return || 0) * 100).toFixed(1)}% · WACC {(Number(row.data?.assumptions?.wacc || 0) * 100).toFixed(1)}%
                                        </dd>
                                    </div>
                                );
                            })}
                        </dl>
                    )}
                </section>
            )}

            <div className="grid items-start gap-4 lg:grid-cols-3">
                {result?.valuations && (
                    <section className={`${cardClass} min-w-0 py-4 lg:col-span-2 ${inputsChanged ? 'opacity-60' : ''}`}>
                        <div className="px-4 pb-3 sm:px-5">
                            <TableTitle as="h4">{copy.modelResults}</TableTitle>
                            <p className={`mt-0.5 text-xs ${mutedClass}`}>{userCustomizedModels ? text.equalWeights : text.sectorWeights}</p>
                        </div>
                        <DataTable variant="compact">
                            <thead>
                                <tr>
                                    <th className="text-left">{copy.model}</th>
                                    <th className="text-right">{copy.value}</th>
                                    <th className="text-right">{text.versusPrice}</th>
                                    <th className="text-right">{copy.weight}</th>
                                </tr>
                            </thead>
                            <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                                {(Object.keys(models) as ModelKey[]).map(key => {
                                    const model = models[key];
                                    const formula = key === 'justified_pe' && pe?.pe_used && pe.eps_metric_used > 0
                                        ? `${epsName} ${fmt(pe.eps_metric_used)} × ${pe.pe_used.toFixed(2)}`
                                        : key === 'justified_pb' && pb?.pb_used && pb.bvps > 0
                                            ? `BVPS ${fmt(pb.bvps)} × ${pb.pb_used.toFixed(2)}`
                                            : text.formulas[key];
                                    const available = isModelAvailable(key, result, isBank);
                                    const value = available ? Number(result.valuations?.[key] || 0) : 0;
                                    return (
                                        <tr key={key} className={model.enabled ? undefined : 'opacity-60'}>
                                            <td>
                                                <label className={`flex items-center gap-3 ${available && !loading ? 'cursor-pointer' : 'cursor-not-allowed'}`}>
                                                    <input type="checkbox" checked={model.enabled} disabled={!available || loading} onChange={() => toggleModel(key)} className="size-4 shrink-0 accent-blue-600" />
                                                    <span>
                                                        <span className="font-semibold text-slate-900 dark:text-slate-100">{model.name}</span>
                                                        <span title={formula} className={`hidden text-xs sm:block ${mutedClass}`}>{formula}</span>
                                                    </span>
                                                </label>
                                            </td>
                                            {available ? <>
                                                <td className="text-right font-semibold tabular-nums text-slate-900 dark:text-slate-100">{fmt(value)}</td>
                                                <td className="text-right">{value > 0 && manualPrice > 0 ? <Upside value={getUpside(value)} /> : '—'}</td>
                                                <td className="text-right tabular-nums">{model.enabled && value > 0 ? `${model.weight.toFixed(0)}%` : '—'}</td>
                                            </> : <td colSpan={3} className={`!pr-3 text-right text-xs ${mutedClass}`}>
                                                {isBank || result.model_diagnostics?.[key]?.applicable === false ? text.notApplicable : copy.noData}
                                            </td>}
                                        </tr>
                                    );
                                })}
                            </tbody>
                        </DataTable>
                        {ev && ev.value > 0 && (
                            <p className={`mt-3 px-4 text-xs tabular-nums sm:px-5 ${mutedClass}`}>
                                EV/EBITDA {times(ev.multiple)} · {fmt(ev.value)} VND ({labels.reference})
                            </p>
                        )}
                        {ratios?.start && ratios.end && (
                            <p className={`mt-3 px-4 text-xs tabular-nums sm:px-5 ${mutedClass}`}>
                                {labels.history} ({ratios.start} – {ratios.end}) · P/E {times(ratios.pe?.median)} · P/B {times(ratios.pb?.median)}
                            </p>
                        )}
                    </section>
                )}

                <form className={`${cardClass} p-4 sm:p-5`} onSubmit={event => { event.preventDefault(); void handleCalculate(); }}>
                    <TableTitle as="h4">{copy.assumptions}</TableTitle>
                    <div className="mt-3 grid grid-cols-2 items-end gap-3">
                        {fields.map(field => (
                            <label key={field.key} className={`text-xs ${mutedClass}`}>
                                {field.label}
                                <input type="number" step="any" value={Number(field.value.toFixed(4)).toString()} onChange={event => handleAssumptionChange(field.key, event.target.value)}
                                    className="mt-1 w-full rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm tabular-nums text-slate-900 focus:outline-2 focus:outline-blue-500 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-100" />
                            </label>
                        ))}
                    </div>
                    {inputsChanged && !loading && <p role="status" className="mt-3 text-xs text-amber-700 dark:text-amber-400">{text.recalculate}</p>}
                    <div className="mt-4 flex gap-2">
                        <button type="submit" disabled={loading} aria-busy={loading} className="flex-1 rounded-lg bg-blue-600 px-3 py-2 text-[13px] font-semibold text-white transition-colors hover:bg-blue-700 disabled:opacity-60">
                            {loading ? text.calculating : text.calculate}
                        </button>
                        <button type="button" onClick={handleReset} disabled={loading} className={secondaryButton}>
                            <RiRefreshLine aria-hidden="true" className="size-4" />{copy.reset}
                        </button>
                    </div>
                </form>
            </div>

            {result && (
                <details className={cardClass}>
                    <summary className="cursor-pointer px-4 py-3 text-sm font-medium text-slate-800 dark:text-slate-200 sm:px-5">{text.howCalculated}</summary>
                    <dl className="space-y-4 border-t border-slate-100 px-4 py-4 text-sm text-slate-600 dark:border-slate-800 dark:text-slate-300 sm:px-5 [&_dt]:font-semibold [&_dt]:text-slate-900 dark:[&_dt]:text-slate-100">
                        {limitedModels && <div>
                            <dt>{copy.modelLimitations}</dt>
                            <dd className="mt-1">{result.model_diagnostics?.fcfe?.applicable === false ? copy.bankModelHint : copy.cashflowModelHint}</dd>
                        </div>}
                        {valuationPolicy && <div>
                            <dt>{copy.selectionTitle}</dt>
                            <dd className="mt-1">
                                {symbol} {copy.classifiedAs} <strong>{businessType}</strong> {copy.belongsTo} {industryPosition}
                                {valuationPolicy.icb_rank && valuationPolicy.icb_cohort_count
                                    ? ` (${copy.sizeRank} #${valuationPolicy.icb_rank}/${valuationPolicy.icb_cohort_count} ${copy.inIndustry})` : ''}. {copy.selectionHint}
                            </dd>
                        </div>}
                        {capm && <div>
                            <dt>{copy.discountTitle}</dt>
                            <dd className="mt-1">
                                Ke {(capm.ke * 100).toFixed(2)}% = Rf {(capm.rf * 100).toFixed(1)}% + β {capm.beta.toFixed(2)} × ERP {(capm.erp * 100).toFixed(1)}%.
                                {capm.debt_weight ? ` WACC ${(capm.wacc * 100).toFixed(2)}% ${copy.combines} ${((1 - capm.debt_weight) * 100).toFixed(1)}% ${copy.equity} + ${(capm.debt_weight * 100).toFixed(1)}% ${copy.afterTaxDebt}.` : ''} {copy.marketAssumptions}
                            </dd>
                        </div>}
                        {growthSuggestion?.analyst_profit_growth !== undefined && growthSuggestion?.historical_used !== undefined && <div>
                            <dt>{copy.automaticGrowth}</dt>
                            <dd className="mt-1">
                                60% {copy.analystForecast} ({(growthSuggestion.analyst_profit_growth * 100).toFixed(2)}%) + 40% {copy.historicalEpsCagr} ({(growthSuggestion.historical_used * 100).toFixed(2)}%) = {(Number(growthSuggestion.used || 0) * 100).toFixed(2)}%.
                            </dd>
                        </div>}
                        {newsOverlay?.available && <div>
                            <dt>{copy.newsImpact}</dt>
                            <dd className="mt-1">
                                {copy.newsSignal}: <strong>{newsTone}</strong> ({newsOverlay.weighted_score?.toFixed(2) ?? '—'}/10), {copy.basedOn} {newsOverlay.article_count} {copy.articles21Days}.{' '}
                                {newsOverlay.applicable
                                    ? <>{copy.reflected} <Upside value={newsOverlay.adjustment_pct * 100} />{newsOverlay.context_target ? <> {copy.to} <strong>{fmt(newsOverlay.context_target)}</strong></> : null}.</>
                                    : copy.insufficientNews} {copy.newsHint}
                            </dd>
                        </div>}
                    </dl>
                </details>
            )}
        </div>
    );
};

export default React.memo(ValuationTab);
