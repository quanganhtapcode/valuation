'use client';


import { DataTable, TableTitle } from '@/components/ui/DataTable';
import { localizedCopy } from '@/lib/i18n/copy';
import { apiUrl } from '@/lib/api/core';

import PeerFrame, { times } from './PeerFrame';
import SegmentedControl from '@/components/ui/SegmentedControl';
import { StockTabDropdown } from './StockTabControls';
import { useLanguage } from '@/contexts/LanguageContext';
import { translations } from '@/lib/i18n/translations';

import React, { useEffect, useMemo, useRef, useState } from 'react';
import StockLink from '@/components/StockLink';
import { localizedPath } from '@/lib/i18n/localePath';
import {
    Card,
    TableHead,
    TableRow,
    TableHeaderCell,
    TableBody,
    TableCell,
} from '@tremor/react';
import { cx } from '@/lib/utils';
import { fetchAPI } from '@/lib/api';

interface BankPeer {
    symbol: string;
    name: string;
    pe: number | null;
    pb: number | null;
    roe: number | null;
    marketCap: number | null;
    nim: number | null;
    cir: number | null;
    casa: number | null;
    npl: number | null;
    ldr: number | null;
    loansGrowth: number | null;
    isCurrent: boolean;
}

type Mode = 'quarter' | 'year';
type MetricKey = 'marketCap' | 'pe' | 'pb' | 'roe' | 'nim' | 'cir' | 'casa' | 'npl' | 'ldr' | 'loansGrowth';
type MetricTone = 'best' | 'worst' | 'neutral';

const METRIC_DIRECTION: Record<MetricKey, 'higher' | 'lower'> = {
    marketCap: 'higher', pe: 'lower', pb: 'lower',
    roe: 'higher', nim: 'higher', cir: 'lower',
    casa: 'higher', npl: 'lower', ldr: 'lower', loansGrowth: 'higher',
};

function toNum(v: unknown): number | null {
    if (v === null || v === undefined || v === '') return null;
    const n = Number(v);
    return isFinite(n) ? n : null;
}

function fmtCap(v: number | null): string {
    if (v === null || v <= 0) return '-';
    if (v >= 1e12) return `${(v / 1e12).toFixed(1)}N`;
    if (v >= 1e9) return `${(v / 1e9).toFixed(1)}T`;
    return `${(v / 1e6).toFixed(0)}M`;
}

function fmtPct(v: number | null): string {
    if (v === null) return '-';
    return `${(v * 100).toFixed(2)}%`;
}

function fmtRatio(v: number | null): string {
    if (v === null) return '-';
    return v.toFixed(2);
}

function getMetricValue(key: MetricKey, peer: BankPeer): number | null {
    if (key === 'cir') {
        const v = toNum(peer.cir);
        return v !== null ? Math.abs(v) : null;
    }
    return toNum(peer[key]);
}

function buildExtremes(peers: BankPeer[]): Record<MetricKey, { best: number | null; worst: number | null }> {
    const keys: MetricKey[] = ['marketCap', 'pe', 'pb', 'roe', 'nim', 'cir', 'casa', 'npl', 'ldr', 'loansGrowth'];
    return keys.reduce((acc, key) => {
        const values = peers
            .map(p => getMetricValue(key, p))
            .filter((v): v is number => v !== null && isFinite(v) && (key === 'pe' || key === 'pb' ? v > 0 : true));
        if (values.length === 0) { acc[key] = { best: null, worst: null }; return acc; }
        const min = Math.min(...values);
        const max = Math.max(...values);
        const higherBetter = METRIC_DIRECTION[key] === 'higher';
        acc[key] = { best: higherBetter ? max : min, worst: higherBetter ? min : max };
        return acc;
    }, {} as Record<MetricKey, { best: number | null; worst: number | null }>);
}

function getTone(
    extremes: Record<MetricKey, { best: number | null; worst: number | null }>,
    key: MetricKey,
    value: number | null,
): MetricTone {
    if (value === null || extremes[key].best === null) return 'neutral';
    if (value === extremes[key].best) return 'best';
    if (value === extremes[key].worst) return 'worst';
    return 'neutral';
}

function toneClass(tone: MetricTone): string {
    if (tone === 'best') return 'text-emerald-600 dark:text-emerald-400';
    if (tone === 'worst') return 'text-red-500 dark:text-red-400';
    return 'text-tremor-content-strong dark:text-dark-tremor-content-strong';
}

function normalizePeer(raw: any): BankPeer {
    return {
        symbol: raw.symbol ?? raw.ticker ?? '',
        name: raw.name ?? raw.organ_name ?? '',
        pe: toNum(raw.pe),
        pb: toNum(raw.pb),
        roe: toNum(raw.roe),
        marketCap: toNum(raw.marketCap ?? raw.market_cap),
        nim: toNum(raw.nim ?? raw.netInterestMargin),
        cir: toNum(raw.cir),
        casa: toNum(raw.casa ?? raw.casaRatio),
        npl: toNum(raw.npl),
        ldr: toNum(raw.ldr),
        loansGrowth: toNum(raw.loansGrowth ?? raw.loans_growth),
        isCurrent: raw.isCurrent ?? false,
    };
}

type Group = 'price' | 'operations';

interface Props {
    symbol: string;
    initialPeers?: any;
}

const BankingPeerTable = ({ symbol, initialPeers }: Props) => {
    const [mode, setMode] = useState<Mode>('quarter');
    // Eleven columns only fit a wide screen; below that one group of five shows at a time.
    const [group, setGroup] = useState<Group>('price');
    const [peers, setPeers] = useState<BankPeer[]>([]);
    const { lang } = useLanguage();
    const copy = translations[lang].detail.analysis;
    const labels = localizedCopy[lang].components_StockDetail_BankingPeerTable;
    const [medianPe, setMedianPe] = useState<number | null>(null);
    const [loading, setLoading] = useState(!initialPeers);
    const fetchKeyRef = useRef('');

    useEffect(() => {
        if (initialPeers && mode === 'quarter' && peers.length === 0) {
            queueMicrotask(() => {
                setPeers((initialPeers.data || []).map(normalizePeer));
                setMedianPe(initialPeers.medianPe ?? null);
                setLoading(false);
            });
        }
    }, [initialPeers]); // eslint-disable-line react-hooks/exhaustive-deps

    useEffect(() => {
        const key = `${symbol}:${mode}`;
        if (fetchKeyRef.current === key) return;
        if (!symbol) return;
        if (mode === 'quarter' && initialPeers && peers.length === 0) return;
        fetchKeyRef.current = key;

        let cancelled = false;
        queueMicrotask(() => {
            if (!cancelled) setLoading(true);
        });
        fetchAPI<any>(apiUrl(`/stocks/${symbol}/peer-valuations?mode=${mode}`))
            .then(res => {
                if (cancelled) return;
                if (res?.success) {
                    setPeers((res.data || []).map(normalizePeer));
                    setMedianPe(res.medianPe ?? null);
                }
            })
            .catch(err => console.error('BankingPeerTable fetch error:', err))
            .finally(() => { if (!cancelled) setLoading(false); });
        return () => { cancelled = true; };
    }, [symbol, mode]); // eslint-disable-line react-hooks/exhaustive-deps

    const groupClass = (column: number) => (column <= 5) === (group === 'price') ? '' : 'hidden xl:table-cell';
    const extremes = useMemo(() => buildExtremes(peers), [peers]);

    return (
        <div className="space-y-3">
            <div className="flex w-full flex-wrap items-center justify-between gap-3">
                <TableTitle>Peers</TableTitle>
                <div className="ml-auto flex flex-wrap items-center justify-end gap-2">
                    {medianPe !== null && (
                        <span className="inline-flex items-center rounded-full border border-blue-200 bg-blue-50 px-3 py-1.5 text-xs font-semibold text-blue-700 dark:border-blue-900 dark:bg-blue-950/30 dark:text-blue-300">
                            {copy.medianPe}: {medianPe.toFixed(2)}
                        </span>
                    )}
                    <StockTabDropdown
                        align="right"
                        label={mode === 'quarter' ? (labels.quarter) : (labels.year)}
                        value={mode}
                        onChange={(value) => setMode(value as Mode)}
                        options={[{ id: 'quarter', label: labels.quarter }, { id: 'year', label: labels.year }]}
                        ariaLabel={labels.comparisonPeriod}
                    />
                </div>
            </div>

            <SegmentedControl className="xl:hidden" value={group} onChange={setGroup} ariaLabel={labels.group}
                options={[{ id: 'price', label: labels.price }, { id: 'operations', label: labels.operations }]} />

            <Card className="overflow-hidden p-0">
                {loading ? (
                <div className="flex items-center justify-center p-12">
                    <div className="spinner" />
                    <span className="ml-3 text-tremor-default text-tremor-content">{copy.loading}</span>
                </div>
            ) : (
                <div className="px-1 pb-4 md:px-4">
                    <PeerFrame peers={peers}>{(rows) => <DataTable variant="fit" className="border-separate border-spacing-0 text-left">
                        <TableHead>
                            <TableRow>
                                {[
                                    copy.ticker, translations[lang].detail.marketCap, 'P/E', 'P/B', 'ROE',
                                    'NIM', 'CIR', 'CASA', 'NPL', 'LDR', copy.loanGrowth,
                                ].map((label, i) => (
                                    <TableHeaderCell
                                        key={label}
                                        className={i > 0 ? cx('text-right', groupClass(i)) : 'sticky left-0 z-20'}
                                    >
                                        {label}
                                    </TableHeaderCell>
                                ))}
                            </TableRow>
                        </TableHead>
                        <TableBody>
                            {rows.map(peer => {
                                const capVal = toNum(peer.marketCap);
                                const peVal = toNum(peer.pe);
                                const pbVal = toNum(peer.pb);
                                const roeVal = toNum(peer.roe);
                                const nimVal = toNum(peer.nim);
                                const cirRaw = toNum(peer.cir);
                                const cirVal = cirRaw !== null ? Math.abs(cirRaw) : null;
                                const casaVal = toNum(peer.casa);
                                const nplVal = toNum(peer.npl);
                                const ldrVal = toNum(peer.ldr);
                                const loanVal = toNum(peer.loansGrowth);

                                return (
                                    <TableRow
                                        key={peer.symbol}
                                        className={cx(
                                            peer.isCurrent
                                                ? 'bg-blue-50 dark:bg-[#17233b]'
                                                : 'hover:bg-gray-50/50 dark:hover:bg-gray-800/20'
                                        )}
                                    >
                                        <TableCell className={cx('sticky left-0 z-10 border-b border-tremor-border dark:border-dark-tremor-border', peer.isCurrent ? 'bg-blue-50 dark:bg-[#17233b]' : 'bg-white dark:bg-gray-900')}>
                                            <div className="flex flex-col">
                                                {peer.isCurrent ? (
                                                    <span className="font-bold text-tremor-default text-blue-600 dark:text-blue-400">
                                                        {peer.symbol}
                                                        <span className="ml-2 hidden sm:inline text-[10px] bg-blue-100 text-blue-700 px-1.5 py-0.5 rounded-full dark:bg-blue-800 dark:text-blue-200 uppercase">{copy.current}</span>
                                                    </span>
                                                ) : (
                                                    <StockLink symbol={peer.symbol}
                                                        href={localizedPath(`/stock/${peer.symbol}`, lang)}
                                                        className="font-semibold text-blue-600 dark:text-blue-400 hover:underline transition-colors"
                                                    >
                                                        {peer.symbol}
                                                    </StockLink>
                                                )}
                                                <span className="mt-1 hidden whitespace-normal break-words text-sm leading-relaxed text-tremor-content dark:text-dark-tremor-content md:block">{peer.name}</span>
                                            </div>
                                        </TableCell>
                                        <TableCell className={cx('text-right font-bold border-b border-tremor-border dark:border-dark-tremor-border', groupClass(1), toneClass(getTone(extremes, 'marketCap', capVal)))}>
                                            {fmtCap(capVal)}
                                        </TableCell>
                                        <TableCell className={cx('text-right border-b border-tremor-border dark:border-dark-tremor-border', groupClass(2))}>
                                            <span className={cx('font-medium', toneClass(getTone(extremes, 'pe', peVal)))}>
                                                {peVal !== null && peVal > 0 ? times(peVal, 1) : '-'}
                                            </span>
                                        </TableCell>
                                        <TableCell className={cx('text-right border-b border-tremor-border dark:border-dark-tremor-border', groupClass(3))}>
                                            <span className={cx('font-medium', toneClass(getTone(extremes, 'pb', pbVal)))}>
                                                {pbVal !== null && pbVal > 0 ? times(pbVal, 2) : '-'}
                                            </span>
                                        </TableCell>
                                        <TableCell className={cx('text-right border-b border-tremor-border dark:border-dark-tremor-border', groupClass(4))}>
                                            <span className={cx('font-medium', toneClass(getTone(extremes, 'roe', roeVal)))}>{fmtPct(roeVal)}</span>
                                        </TableCell>
                                        <TableCell className={cx('text-right border-b border-tremor-border dark:border-dark-tremor-border', groupClass(5))}>
                                            <span className={cx('font-medium', toneClass(getTone(extremes, 'nim', nimVal)))}>{fmtPct(nimVal)}</span>
                                        </TableCell>
                                        <TableCell className={cx('text-right border-b border-tremor-border dark:border-dark-tremor-border', groupClass(6))}>
                                            <span className={cx('font-medium', toneClass(getTone(extremes, 'cir', cirVal)))}>{fmtPct(cirVal)}</span>
                                        </TableCell>
                                        <TableCell className={cx('text-right border-b border-tremor-border dark:border-dark-tremor-border', groupClass(7))}>
                                            <span className={cx('font-medium', toneClass(getTone(extremes, 'casa', casaVal)))}>{fmtPct(casaVal)}</span>
                                        </TableCell>
                                        <TableCell className={cx('text-right border-b border-tremor-border dark:border-dark-tremor-border', groupClass(8))}>
                                            <span className={cx('font-medium', toneClass(getTone(extremes, 'npl', nplVal)))}>{fmtPct(nplVal)}</span>
                                        </TableCell>
                                        <TableCell className={cx('text-right border-b border-tremor-border dark:border-dark-tremor-border', groupClass(9))}>
                                            <span className={cx('font-medium', toneClass(getTone(extremes, 'ldr', ldrVal)))}>{fmtRatio(ldrVal)}</span>
                                        </TableCell>
                                        <TableCell className={cx('text-right border-b border-tremor-border dark:border-dark-tremor-border', groupClass(10))}>
                                            <span className={cx('font-medium', toneClass(getTone(extremes, 'loansGrowth', loanVal)))}>{fmtPct(loanVal)}</span>
                                        </TableCell>
                                    </TableRow>
                                );
                            })}
                        </TableBody>
                    </DataTable>}</PeerFrame>
                </div>
                )}
            </Card>
        </div>
    );
};

export default React.memo(BankingPeerTable);
