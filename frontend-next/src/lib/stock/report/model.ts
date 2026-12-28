import type { Lang } from '@/lib/i18n/translations';
import type { ValuationResult } from '@/lib/types';
import { sectorName } from '@/lib/stock/sectors';
import { VALUATION_MODEL_KEYS, verdictOf, type ModelKey } from '@/lib/stock/valuationModels';

/** Everything the Excel and PDF reports show, read once from the valuation response. */

export type Row = Record<string, unknown>;
export interface History { income: Row[]; balance: Row[]; cashflow: Row[]; years: number[] }
export type CompanyKind = 'bank' | 'insurance' | 'general';
export type CaseKey = 'bear' | 'base' | 'bull';
export type DcfKey = 'fcfe' | 'fcff';

export interface ReportSource {
    symbol: string;
    name: string;
    lang: Lang;
    result: ValuationResult;
    weights: Partial<Record<ModelKey, number>>;
    history: History;
    date: Date;
}

export interface ModelLine {
    key: ModelKey;
    value: number;
    /** Weight as set on the page, in percent. */
    weight: number;
    /** Share of the fair value after dropping models without a value. */
    share: number;
    applicable: boolean;
}

export interface Peer { symbol: string; marketCap: number; pe: number; pb: number; roe: number }

export type Report = ReturnType<typeof buildReport>;

export function num(value: unknown, fallback = 0): number {
    if (value == null || value === '') return fallback;
    const n = Number(value);
    return Number.isFinite(n) ? n : fallback;
}

const obj = (value: unknown) => (value && typeof value === 'object' ? value : {}) as Row;

export interface DcfInput {
    base: number; growth: number; rate: number; terminal: number; years: number; factor: number; bridge: number;
}

/** Equity value per share, with growth fading toward the terminal rate as on the server. */
export function dcfValue({ base, growth, rate, terminal, years, factor, bridge }: DcfInput): number {
    if (base <= 0 || rate <= 0 || years < 1) return 0;
    const g = Math.max(0, terminal >= rate ? rate - 0.01 : terminal);
    let cash = base;
    let value = 0;
    for (let t = 1; t <= years; t++) {
        cash *= 1 + growth + (g - growth) * (t - 1) / years;
        value += cash / (1 + rate) ** t;
    }
    value += cash * factor * (1 + g) / (rate - g) / (1 + rate) ** years;
    return Math.max(0, value + bridge);
}

export function buildReport({ symbol, name, lang, result, weights, history, date }: ReportSource) {
    const inputs = obj(result.inputs);
    const exported = obj(result.export);
    const calculation = obj(exported.calculation);
    const comparables = obj(exported.comparables);
    const fcfe = obj(calculation.dcf_fcfe);
    const fcff = obj(calculation.dcf_fcff);
    const pe = obj(calculation.justified_pe);
    const pb = obj(calculation.justified_pb);
    const fcfeDetails = obj(result.fcfe_details);
    const fcffDetails = obj(result.fcff_details);
    const capital = obj(inputs.capital_structure);
    const sheet = obj(inputs.balance_sheet_components);
    const growthPlan = obj(inputs.growth_suggestion);
    const policy = obj(inputs.valuation_policy);
    const capm = result.wacc_suggestion;

    const price = num(inputs.current_price);
    const shares = num(inputs.shares_outstanding);
    const values = obj(result.valuations);

    // The page always totals 100; the server's own weights can fall short when a model is dropped.
    const total = VALUATION_MODEL_KEYS.reduce((sum, key) => sum + num(weights[key]), 0);
    const lines: ModelLine[] = VALUATION_MODEL_KEYS.map(key => {
        const diagnostic = result.model_diagnostics?.[key];
        const usable = !diagnostic || (diagnostic.available && diagnostic.applicable);
        return { key, value: usable ? num(values[key]) : 0, weight: total > 0 ? num(weights[key]) / total * 100 : 0, share: 0, applicable: diagnostic?.applicable !== false };
    });
    const active = lines.reduce((sum, line) => sum + (line.value > 0 ? line.weight : 0), 0);
    for (const line of lines) line.share = active > 0 && line.value > 0 ? line.weight / active : 0;
    const blend = (caseValues: Row) => lines.reduce((sum, line) => sum + line.share * num(caseValues[line.key]), 0);
    const fair = blend(Object.fromEntries(lines.map(line => [line.key, line.value])));
    const change = (value: number) => (price > 0 && value > 0 ? value / price - 1 : 0);

    const cases = (['bear', 'base', 'bull'] as const).map(key => {
        const scenario = result.scenarios?.[key];
        const a = obj(scenario?.assumptions);
        const caseValues = obj(scenario?.valuations);
        const value = blend(caseValues);
        return {
            key, value, upside: change(value), values: caseValues,
            growth: num(a.growth), terminal: num(a.terminal_growth), ke: num(a.required_return),
            wacc: num(a.wacc), peFactor: num(a.pe_factor, num(a.multiple_factor, 1)),
            pbFactor: num(a.pb_factor, num(a.multiple_factor, 1)),
        };
    });

    const growth = num(fcfeDetails.annual_growth);
    const terminal = num(fcfeDetails.terminal_growth);
    const ke = num(fcfeDetails.discount_rate);
    const wacc = num(fcffDetails.discount_rate);
    const years = Math.max(1, Math.min(20, Math.trunc(num(fcfeDetails.years, 5))));
    const perShare = (field: string) => num(fcffDetails[field]);
    const cash = perShare('cash_per_share');
    const investments = perShare('long_term_investments_per_share');
    const minority = perShare('minority_interest_per_share');
    const debt = perShare('debt_per_share');

    const dcfOf = (key: DcfKey) => {
        const details = key === 'fcfe' ? fcfeDetails : fcffDetails;
        const calc = key === 'fcfe' ? fcfe : fcff;
        const input: DcfInput = {
            base: num(details.base_cashflow_per_share), growth, rate: key === 'fcfe' ? ke : wacc, terminal, years,
            factor: num(calc.terminal_factor, 1), bridge: cash + investments - minority - (key === 'fcff' ? debt : 0),
        };
        return {
            input,
            usable: (lines.find(line => line.key === key)?.value ?? 0) > 0,
            applicable: lines.find(line => line.key === key)?.applicable !== false,
            flows: (Array.isArray(details.cashflows) ? details.cashflows : []) as { t: number; growth: number; cashflow: number; pv: number }[],
            pvFlows: num(details.pv_sum),
            pvTerminal: num(details.terminal_value_discounted),
            terminalShare: num(details.terminal_value_share),
            equity: num(values[key]),
        };
    };

    const peers: Peer[] = (Array.isArray(comparables.peers_detailed) ? comparables.peers_detailed as Row[] : [])
        .map(peer => ({
            symbol: String(peer.symbol ?? ''), marketCap: num(peer.market_cap), pe: num(peer.pe), pb: num(peer.pb), roe: num(peer.roe) / 100,
        }))
        .filter(peer => peer.symbol)
        .sort((a, b) => b.marketCap - a.marketCap);
    const pePeers = obj(comparables.pe_ttm);
    const pbPeers = obj(comparables.pb);

    const archetype = String(policy.archetype ?? (inputs.is_bank ? 'bank' : 'general'));
    const kind: CompanyKind = archetype === 'bank' || archetype === 'insurance' ? archetype : 'general';
    const coverage = obj(result.model_coverage);

    return {
        symbol, name: name || symbol, lang, date, kind, archetype,
        industry: sectorName(String(inputs.industry ?? ''), lang),
        price, shares, fair, upside: change(fair), verdict: verdictOf(fair, price),
        marketCap: num(capital.market_cap, price * shares),
        eps: num(inputs.eps_ttm), bvps: num(inputs.bvps),
        lines, cases,
        rates: {
            growth, terminal, ke, wacc, years, tax: num(fcff.tax_rate, 0.2), stable: num(pe.stable_growth, terminal),
            suggested: growthPlan.used == null ? null : num(growthPlan.used),
            sectorFallback: growthPlan.source === 'sector fallback'
                || (growthPlan.historical_used != null && obj(inputs.eps_growth_3y).cagr == null && obj(inputs.eps_growth_suggestion).cagr == null),
            analystGrowth: growthPlan.analyst_profit_growth == null ? null : num(growthPlan.analyst_profit_growth),
            pastGrowth: num(growthPlan.historical_used, num(growthPlan.used)),
            floor: num(growthPlan.floor, -1), ceiling: num(growthPlan.ceiling, 1),
            rf: num(capm?.rf, 0.045), beta: num(capm?.beta, 1), erp: num(capm?.erp, 0.09), debtCost: num(capm?.cost_of_debt, 0.08),
            capitalDebt: num(capital.total_debt),
        },
        flow: {
            operating: num(fcfe.operating_cf), capex: num(fcfe.capex_net), depreciation: num(fcfe.depreciation),
            interest: num(fcff.interest_expense), profit: num(fcfe.group_net_income), debt: num(fcfe.total_debt),
            pastBorrowing: num(fcfe.reported_net_borrowing),
            periods: Array.isArray(fcfe.base_periods) ? fcfe.base_periods.length : 0,
        },
        position: {
            cash: num(sheet.cash), investments: num(sheet.long_term_investments), minority: num(sheet.minority_interest), debt: num(sheet.total_debt),
            year: num(sheet.period_year), quarter: num(sheet.period_quarter),
            perShare: { cash, investments, minority, debt },
        },
        dcf: { fcfe: dcfOf('fcfe'), fcff: dcfOf('fcff') },
        pe: {
            eps: num(pe.eps_metric_used), basis: String(pe.eps_metric_label ?? 'eps_ttm'), peer: num(pe.peer_median_pe),
            ntm: num(pe.eps_ntm, pe.eps_metric_label === 'eps_ntm_proxy' ? num(pe.eps_metric_used) : 0),
            estimated: pe.eps_metric_label === 'eps_ntm_proxy' || !!pe.partial_forecast_weight,
            peerUsed: num(pe.peer_pe_used, num(pe.peer_median_pe)),
            forward: pe.peer_pe_is_forward === true, roe: num(pe.roe_used_pct) / 100, justified: num(pe.fundamental_pe),
            blended: pe.fundamental_applies === true, used: num(pe.pe_used), count: num(pePeers.count),
        },
        pb: {
            peerUsed: num(pb.peer_pb_used, num(pb.peer_median_pb)),
            historic: num(pb.historical_pb), bookNtm: num(pb.bvps_ntm), peerNtm: num(pb.peer_pb_ntm),
            peer: num(pb.peer_median_pb), roe: num(pb.roe_used), justified: num(pb.fundamental_pb),
            blended: pb.fundamental_applies === true, used: num(pb.pb_used), count: num(pbPeers.count),
        },
        peers, peersCut: comparables.peers_detailed_truncated === true,
        coverage: { low: coverage.low === true, wide: coverage.wide_spread === true, share: num(coverage.weight_share, 1), spread: num(coverage.spread) },
        history,
    };
}
