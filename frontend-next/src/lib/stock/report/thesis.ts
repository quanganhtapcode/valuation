import { locales } from '@/lib/i18n/localePath';
import type { Lang } from '@/lib/i18n/translations';
import type { Extras } from './extras';
import { dcfValue, type Report } from './model';
import type { InvestmentPoint } from './research';
import { readStatements } from './statements';
import { fill, reportText, thesisText } from './text';

/** Rounded, without a negative zero. */
const tenth = (value: number) => Math.round(value * 10) / 10 || 0;

export function formatter(lang: Lang) {
    const plain = (digits: number) => new Intl.NumberFormat(locales[lang], { minimumFractionDigits: digits, maximumFractionDigits: digits });
    const [whole, one, two] = [plain(0), plain(1), plain(2)];
    return {
        money: (value: number) => whole.format(Math.round(value) || 0),
        percent: (value: number) => `${one.format(tenth(value * 100))}%`,
        signed: (value: number) => `${tenth(value * 100) > 0 ? '+' : ''}${one.format(tenth(value * 100))}%`,
        times: (value: number) => one.format(value),
        exact: (value: number) => two.format(value),
        day: (iso: string) => (iso ? new Date(`${iso}T00:00:00`).toLocaleDateString(locales[lang], { day: '2-digit', month: '2-digit', year: 'numeric' }) : ''),
    };
}

/** "above", "below" or "equal", so each language can keep its own word order. */
export const side = (gap: number) => (Math.abs(gap) < 0.01 ? 'equal' : gap > 0 ? 'above' : 'below');

/**
 * The arguments for and against the stock, each backed by a number in the
 * report. The reasons are the fallback for symbols without researched theses.
 */
export function buildThesis(report: Report, extras: Extras) {
    const t = reportText[report.lang].pdf;
    const n = formatter(report.lang);
    const { price, cases, rates, position, pe, pb, coverage, history, kind } = report;
    const { line, ratio } = readStatements(kind, history);
    const move = (value: number) => (Math.abs(value) < 0.005 ? t.flat : fill(value > 0 ? t.up : t.down, { pct: n.percent(Math.abs(value)) }));
    const last = history.years.length - 1;
    const reasons: string[] = [];
    const dangers: string[] = [];

    const ahead = extras.forecasts.filter(row => row.forecast && row.profitGrowth !== null);
    const [first, second] = ahead;
    if (first?.profitGrowth && first.profitGrowth > 0 && (!second?.profitGrowth || second.profitGrowth > 0)) {
        reasons.push(second?.profitGrowth
            ? fill(t.reasons.forecast, { year1: first.year, change1: move(first.profitGrowth), year2: second.year, change2: move(second.profitGrowth) })
            : fill(t.reasons.forecastOne, { year1: first.year, change1: move(first.profitGrowth) }));
    }
    for (const row of ahead) {
        if (row.profitGrowth! < -0.005) dangers.push(fill(t.dangers.forecast, { year: row.year, change: move(row.profitGrowth!) }));
        else if (row.revenueGrowth !== null && row.revenueGrowth < -0.05) dangers.push(fill(t.dangers.revenue, { year: row.year, change: move(row.revenueGrowth) }));
    }
    const quarterChange = extras.quarter?.profitChange;
    if (extras.quarter && quarterChange != null && quarterChange < -0.05) dangers.push(fill(t.dangers.quarter, { period: extras.quarter.period, change: move(quarterChange) }));

    const profits = line('parentProfit');
    const [start, end] = [profits[0], profits[last]];
    if (last >= 3 && start && end && start > 0 && end > start) {
        const pace = (end / start) ** (1 / last) - 1;
        if (pace >= 0.08) reasons.push(fill(t.reasons.growth, { pct: n.percent(pace), from: history.years[0], to: history.years[last] }));
    }

    if (pb.roe > 0) {
        const values = { roe: n.percent(pb.roe), ke: n.percent(rates.ke) };
        if (pb.roe > rates.ke + 0.01) reasons.push(fill(t.reasons.roe, values));
        else if (pb.roe < rates.ke - 0.01) dangers.push(fill(t.dangers.roe, values));
    }

    const trailing = report.eps > 0 ? price / report.eps : 0;
    if (trailing > 0 && pe.peer > 0 && pe.count >= 5) {
        const values = { pe: n.times(trailing), peer: n.times(pe.peer) };
        if (trailing < pe.peer * 0.9) reasons.push(fill(t.reasons.cheap, values));
        else if (trailing > pe.peer * 1.2) dangers.push(fill(t.dangers.expensive, values));
    }

    if (kind === 'general' && report.archetype !== 'securities') {
        const net = position.cash - position.debt;
        if (net > report.marketCap * 0.05 && report.marketCap > 0) reasons.push(fill(t.reasons.cash, { value: n.money(net / 1e9), share: n.percent(net / report.marketCap) }));
        const leverage = ratio('debtToEquity')[last];
        if (leverage !== null && leverage > 1) dangers.push(fill(t.dangers.leverage, { value: n.times(leverage) }));
        const cover = ratio('interestCover')[last];
        if (cover !== null && cover > 0 && cover < 3) dangers.push(fill(t.dangers.cover, { value: n.times(cover) }));
        if (report.dcf.fcff.applicable && report.dcf.fcff.input.base <= 0) dangers.push(t.dangers.cash);
    }

    const bear = cases[0];
    if (bear.value > 0 && bear.upside > 0.03) reasons.push(fill(t.reasons.bear, { pct: n.percent(bear.upside) }));
    else if (bear.value > 0 && bear.upside < -0.03) dangers.push(fill(t.dangers.bear, { pct: n.percent(-bear.upside) }));

    const average = extras.technical?.average200;
    if (average && price < average * 0.95) dangers.push(fill(t.dangers.trend, { pct: n.percent(1 - price / average) }));
    if (report.archetype === 'real_estate') dangers.push(t.dangers.property);
    const shown = report.dcf.fcff.usable ? report.dcf.fcff : report.dcf.fcfe;
    const dcfCounts = report.lines.some(entry => (entry.key === 'fcff' || entry.key === 'fcfe') && entry.share > 0);
    if (dcfCounts && shown.terminalShare > 0.6) dangers.push(fill(t.dangers.terminal, { pct: n.percent(shown.terminalShare) }));
    if (coverage.wide && !(coverage.low && report.fair > 0)) dangers.push(fill(t.dangers.spread, { value: n.times(coverage.spread) }));

    return { reasons: reasons.length ? reasons.slice(0, 3) : [t.reasons.none], dangers };
}

/** Change one input only, holding all other model contributions and shares fixed. */
export function valuationBridge(report: Report) {
    const { lang, lines, rates, pe, pb, fair, bvps } = report;
    const copy = thesisText[lang];
    const n = formatter(lang);
    const notes: string[] = [];
    const stresses: string[] = [];
    let dcfLoss = 0;
    let hasDcf = false;
    for (const { key, share, value } of lines) {
        if (!(share > 0 && value > 0)) continue;
        if (key === 'fcfe' || key === 'fcff') {
            hasDcf = true;
            const { input } = report.dcf[key];
            const base = dcfValue(input);
            const stressed = dcfValue({ ...input, growth: input.growth - 0.01 });
            // Skip the illustration if inputs cannot reproduce the backend's value.
            if (Math.abs(base - value) > 1) dcfLoss = NaN;
            else dcfLoss += share * (base - stressed);
        }
        if (key !== 'justified_pe' && key !== 'justified_pb') continue;
        const earnings = key === 'justified_pe';
        const amount = earnings ? pe.eps : bvps;
        const multiple = earnings ? pe.used : pb.used;
        if (!(amount > 0 && multiple > 0) || Math.abs(amount * multiple - value) > 1) continue;
        const metric = earnings ? (pe.basis === 'eps_cycle_ntm' || pe.basis === 'eps_mid_cycle' ? reportText[lang].epsBasis[pe.basis]
            : pe.forward ? 'EPS NTM' : 'EPS TTM') : 'BVPS';
        notes.push(fill(copy.multiple, {
            name: earnings ? 'P/E' : 'P/B', metric, weight: n.percent(share),
            amount: n.money(amount), multiple: n.exact(multiple), value: n.money(value),
        }));
        const low = fair - 0.1 * share * value;
        if (n.money(low) !== n.money(fair)) stresses.push(fill(copy.stressMultiple, { metric, base: n.money(fair), low: n.money(low) }));
    }
    if (hasDcf && rates.suggested !== null) {
        const basis = rates.sectorFallback ? copy.sector : copy.past;
        notes.unshift([
            fill(rates.analystGrowth === null ? copy.single : copy.blend, {
                basis, past: n.percent(rates.pastGrowth), analyst: n.percent(rates.analystGrowth ?? 0),
            }),
            fill(copy.actual, { suggested: n.exact(rates.suggested * 100) + '%', actual: n.exact(rates.growth * 100) + '%' }),
        ].join(lang === 'cn' ? '' : ' '));
    }
    if (dcfLoss >= 1 && dcfLoss <= fair) {
        stresses.unshift(fill(copy.stress, { base: n.money(fair), low: n.money(fair - dcfLoss) }));
    }
    return { notes, stresses };
}


/** Show the company-wide benchmark separately from each operating KPI. */
export function thesisReference(driver: InvestmentPoint['driver'], report: Report, extras: Extras) {
    const { lang, history, kind } = report;
    const t = reportText[lang];
    const n = formatter(lang);
    const last = history.years.at(-1);
    if (driver === 'cashflow' && last) {
        const { line } = readStatements(kind, history);
        const cash = line('operatingCash').at(-1);
        const capex = line('capex').at(-1);
        if (cash != null && capex != null) {
            return `${last} · ${t.lines.operatingCash} ${n.money(cash / 1e9)} · ${t.lines.capex} ${n.money(Math.abs(capex) / 1e9)} (${t.units.billion})`;
        }
    }
    const key = driver === 'revenue' ? 'revenueGrowth' : driver === 'roe' || driver === 'capital' ? 'roe' : 'profitGrowth';
    const label = key === 'roe' ? 'ROE' : t.pdf[key];
    const rates = extras.forecasts.flatMap(row => {
        const value = row[key];
        return row.forecast && value !== null ? [`${row.year}F  ${n.percent(value)}`] : [];
    });
    return rates.length ? [thesisText[lang].benchmark, label, ...rates].join('  ·  ') : '';
}
