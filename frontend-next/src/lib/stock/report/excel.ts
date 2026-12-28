import ExcelJS from 'exceljs';
import { VERDICT_LIMITS, type ModelKey } from '@/lib/stock/valuationModels';
import { locales } from '@/lib/i18n/localePath';
import { translations } from '@/lib/i18n/translations';
import { BLUE, FONT, MUTED, NAVY, Pad, fillResults, letter, type Ref } from './pad';
import type { CaseKey, DcfKey, Report } from './model';
import { dcfValue } from './model';
import { fillRatio, lineValue, ratiosOf, statementLines, type LineKey } from './statements';
import { fill, reportText, type ReportText } from './text';

const BILLION = 1e9;
const CASES: CaseKey[] = ['bear', 'base', 'bull'];
const STEPS = [-0.02, -0.01, 0, 0.01, 0.02];
const TERMINAL_STEPS = [-0.01, -0.005, 0, 0.005, 0.01];

type Assumptions = ReturnType<typeof assumptionsSheet>;
type Dcf = ReturnType<typeof dcfSheet>;

/** Sheet with every input. The other sheets only hold formulas that point here. */
function assumptionsSheet(book: ExcelJS.Workbook, report: Report, t: ReportText) {
    const pad = new Pad(book.addWorksheet(t.sheets.assumptions), 3, [46, 20, 62]);
    const { f } = pad;
    const { rates, flow, position, pe, pb } = report;
    pad.title(`${t.sheets.assumptions} — ${report.symbol}`, t.legendInput);

    pad.section(t.market);
    const price = pad.entry(`${t.price} (${t.units.vnd})`, report.price, 'money', 'input');
    const shares = pad.entry(t.shares, report.shares, 'money', 'input');
    const eps = pad.entry(`${t.eps} (${t.units.vnd})`, report.eps, 'money', 'input');
    const bvps = pad.entry(`${t.bvps} (${t.units.vnd})`, report.bvps, 'money', 'input');
    pad.entry(`${t.marketCap} (${t.units.billion})`, f`${price}*${shares}/${BILLION}`, 'billion');
    pad.gap();

    // The calculated rate applies unless the user typed one. When the page used
    // its own rate, that rate starts in the override cell.
    const choose = (computed: Ref, expected: number, actual: number, name: string) => {
        const typed = Math.abs(expected - actual) > 5e-6 ? actual : null;
        const own = pad.entry(t.override, typed, 'rate', 'input');
        return pad.entry(name, f`IF(${own}="",${computed},${own})`, 'rate', 'total');
    };
    const round = (value: number, digits: number) => Math.round(value * 10 ** digits + 1e-9) / 10 ** digits;

    pad.section(t.rates);
    const rf = pad.entry(t.rf, rates.rf, 'rate', 'input');
    const beta = pad.entry(t.beta, rates.beta, 'times', 'input');
    const erp = pad.entry(t.erp, rates.erp, 'rate', 'input');
    const capm = pad.entry(t.keFormula, f`ROUND(${rf}+${beta}*${erp},4)`, 'rate', 'calc', 'Rf + β × ERP');
    const ke = choose(capm, round(rates.rf + rates.beta * rates.erp, 4), rates.ke, t.ke);
    const debtCost = pad.entry(t.debtCost, rates.debtCost, 'rate', 'input');
    const tax = pad.entry(t.tax, rates.tax, 'rate', 'input');
    const capitalDebt = pad.entry(`${t.capitalDebt} (${t.units.billion})`, rates.capitalDebt / BILLION, 'billion', 'input');
    const marketCap = pad.entry(`${t.marketCap} (${t.units.billion})`, report.marketCap / BILLION, 'billion', 'input');
    const debtWeight = pad.entry(t.debtWeight, f`IF(${capitalDebt}+${marketCap}>0,${capitalDebt}/(${capitalDebt}+${marketCap}),0)`, 'rate');
    const waccCell = pad.entry(t.waccFormula, f`ROUND(MAX(0.08,MIN(0.35,(1-${debtWeight})*(${rf}+${beta}*${erp})+${debtWeight}*${debtCost}*(1-${tax}))),4)`, 'rate', 'calc', t.waccNote);
    const weight = rates.capitalDebt + report.marketCap > 0 ? rates.capitalDebt / (rates.capitalDebt + report.marketCap) : 0;
    const waccExpected = Math.max(0.08, Math.min(0.35, (1 - weight) * (rates.rf + rates.beta * rates.erp) + weight * rates.debtCost * (1 - rates.tax)));
    const wacc = choose(waccCell, round(waccExpected, 4), rates.wacc, t.wacc);
    pad.gap();

    pad.section(t.growth);
    const past = pad.entry(t.growthPast, rates.pastGrowth, 'rate', 'input');
    const analyst = pad.entry(t.growthAnalyst, rates.analystGrowth, 'rate', 'input');
    const floor = pad.entry(t.growthFloor, rates.floor, 'rate', 'input');
    const ceiling = pad.entry(t.growthCeiling, rates.ceiling, 'rate', 'input');
    const blended = rates.analystGrowth === null ? rates.pastGrowth : 0.6 * rates.analystGrowth + 0.4 * rates.pastGrowth;
    const growthCell = pad.entry(t.growthFormula, f`ROUND(MAX(${floor},MIN(${ceiling},IF(${analyst}="",${past},0.6*${analyst}+0.4*${past}))),3)`, 'rate', 'calc', t.growthNote);
    const growth = choose(growthCell, round(Math.max(rates.floor, Math.min(rates.ceiling, blended)), 3), rates.growth, t.growthFirst);
    const terminal = pad.entry(t.growthTerminal, rates.terminal, 'rate', 'input');
    const stable = pad.entry(t.growthStable, f`MIN(${terminal},MAX(0,${ke}-0.01))`, 'rate', 'calc', t.stableNote);
    const years = pad.entry(t.years, rates.years, 'whole', 'data', t.yearsNote);
    pad.gap();

    pad.section(`${t.flowBase} (${t.units.billion})`);
    pad.note(fill(t.flowAverage, { count: flow.periods }));
    const operating = pad.entry(t.operating, flow.operating / BILLION, 'billion', 'input');
    const capex = pad.entry(t.capex, flow.capex / BILLION, 'billion', 'input');
    const depreciation = pad.entry(t.depreciation, flow.depreciation / BILLION, 'billion', 'input');
    const interest = pad.entry(t.interest, flow.interest / BILLION, 'billion', 'input');
    const profit = pad.entry(t.groupProfit, flow.profit / BILLION, 'billion', 'input');
    pad.entry(t.pastBorrowing, flow.pastBorrowing / BILLION, 'billion', 'data');
    pad.gap();

    pad.section(`${t.balance} (${t.units.billion})`);
    if (position.year) pad.note(fill(t.balanceDate, { quarter: position.quarter, year: position.year }));
    const cash = pad.entry(t.cash, position.cash / BILLION, 'billion', 'input');
    const investments = pad.entry(t.investments, position.investments / BILLION, 'billion', 'input');
    const minority = pad.entry(t.minority, position.minority / BILLION, 'billion', 'input');
    const debt = pad.entry(t.debt, position.debt / BILLION, 'billion', 'input');
    pad.gap();

    pad.section(t.sheets.multiples);
    const epsBasis = t.epsBasis[pe.basis as keyof typeof t.epsBasis] ?? t.epsBasis.eps_ttm;
    const epsUsed = pe.basis === 'eps_ntm_proxy' ? pad.entry(t.epsUsed, f`${eps}*(1+${growth})`, 'money', 'calc', epsBasis)
        : pe.basis === 'eps_ttm' ? pad.entry(t.epsUsed, f`${eps}`, 'money', 'calc', epsBasis)
            : pad.entry(t.epsUsed, pe.eps, 'money', 'input', epsBasis);
    pad.entry(`P/E: ${t.peerMedian}`, pe.peer, 'times', 'input', t.peerNote);
    const pePeer = pad.entry(`P/E: ${t.peerAdjusted}`, pe.peerUsed, 'times', 'input');
    if (pe.ntm > 0) pad.entry('EPS NTM', pe.ntm, 'money', 'input');
    const peRoe = pad.entry(`P/E: ${t.roeUsed}`, pe.roe, 'rate', 'input');
    const peBlend = pad.entry(`P/E: ${t.blendFlag}`, pe.blended ? 1 : 0, 'whole', 'input');
    const spotPeer = pad.entry(`P/B: ${t.peerMedian}`, pb.peer, 'times', 'input', t.peerNote);
    const bookNtm = pad.entry('BVPS NTM', pb.bookNtm || null, 'money', 'input');
    const pbNtm = pad.entry('P/B NTM · ' + t.peers, pb.peerNtm || null, 'times', 'input');
    const comparable = pad.entry(`P/B: ${t.peerAdjusted}`, f`IF(AND(${pbNtm}>0,${bookNtm}>0,${bvps}>0),${pbNtm}*${bookNtm}/${bvps},${spotPeer})`, 'times');
    const historical = pad.entry('P/B · ' + t.historicalMedian, pb.historic || null, 'times', 'data');
    const pbPeer = pad.entry('P/B · ' + t.peerAdjusted + ' (80/20)', f`IF(AND(${historical}>0,${comparable}>0),0.8*${comparable}+0.2*${historical},${comparable})`, 'times');
    const pbRoe = pad.entry(`P/B: ${t.roeUsed}`, pb.roe, 'rate', 'input');
    const pbBlend = pad.entry(`P/B: ${t.blendFlag}`, pb.blended ? 1 : 0, 'whole', 'input');
    pad.gap();

    pad.section(`${t.weights} (%)`);
    const first = pad.row;
    const weights = Object.fromEntries(report.lines.map(entry => {
        const ref = pad.entry(t.models[entry.key], entry.weight, 'times', 'input');
        pad.sheet.getCell(ref.cell).dataValidation = { type: 'decimal', operator: 'between', formulae: [0, 100], showErrorMessage: true, error: '0–100' };
        return [entry.key, ref];
    })) as Record<ModelKey, Ref>;
    const weightTotal = pad.entry(t.total, { formula: `SUM(B${first}:B${pad.row - 1})` }, 'times', 'total');

    // 0 switches a DCF off: the sector does not suit it, or equity is negative.
    const dcfOn = Object.fromEntries((['fcfe', 'fcff'] as const).map(key => {
        const { usable, input } = report.dcf[key];
        return [key, pad.entry(`${t.useDcf}: ${key.toUpperCase()}`, usable || dcfValue(input) === 0 && report.dcf[key].applicable ? 1 : 0, 'whole', 'input')];
    })) as Record<DcfKey, Ref>;

    return {
        price, shares, eps, bvps, ke, wacc, tax, growth, terminal, stable, years, operating, capex, depreciation, interest, profit,
        cash, investments, minority, debt, epsUsed, pePeer, peRoe, peBlend, pbPeer, pbRoe, pbBlend, weights, weightTotal, dcfOn,
    };
}

/** FCFE and FCFF from base cash flow to value per share, then the workings for scenarios and sensitivity. */
function dcfSheet(book: ExcelJS.Workbook, report: Report, t: ReportText, a: Assumptions) {
    const years = report.rates.years;
    const first = 3;                      // column of forecast year 1
    const last = first + years - 1;
    const pad = new Pad(book.addWorksheet(t.sheets.dcf), last + 3, [48, 16, ...Array.from({ length: years }, () => 12), 14, 14, 14]);
    const { f } = pad;
    pad.title(`${t.sheets.dcf} — ${report.symbol}`, t.legendFormula);

    const build = (key: DcfKey) => {
        const equity = key === 'fcfe';
        const rate = equity ? a.ke : a.wacc;
        pad.section(t.models[key]);
        pad.note(`${t.flowBase} (${t.units.billion})`);
        const operating = pad.entry(t.operating, f`${a.operating}`, 'billion');
        const capex = pad.entry(t.capex, f`-${a.capex}`, 'billion');
        const extra = equity ? pad.entry(t.plusBorrowing, f`${a.debt}*${a.stable}`, 'billion') : pad.entry(t.plusInterest, f`${a.interest}*(1-${a.tax})`, 'billion');
        const total = pad.entry(t.baseTotal, f`${operating}+${capex}+${extra}`, 'billion', 'total');
        const base = pad.entry(`${t.baseFlow} (${t.units.vnd})`, f`IF(${a.shares}>0,${total}*${BILLION}/${a.shares},0)`);
        const profit = equity ? f`${a.profit}`.formula : f`(${a.profit}+${extra})`.formula;
        const factor = pad.entry(t.factor, {
            formula: `IF(${total.cell}>0,MAX(0,MIN(${total.cell}-MAX(0,${f`${a.depreciation}-${a.capex}`.formula}),${profit})/${total.cell}),1)`,
        }, 'percent', 'calc', t.factorNote);
        const terminal = pad.entry(t.growthTerminal, f`MAX(0,IF(${a.terminal}>=${rate},${rate}-0.01,${a.terminal}))`, 'rate');
        pad.gap();

        pad.heads([t.projection, report.date.getFullYear(), ...Array.from({ length: years }, (_, i) => report.date.getFullYear() + i + 1)], '0');
        const rows = { period: pad.row, growth: pad.row + 1, cash: pad.row + 2, discount: pad.row + 3, present: pad.row + 4 };
        pad.label(t.period, 'calc', rows.period);
        pad.label(`${t.growth} (${t.fades})`, 'calc', rows.growth);
        pad.label(t.flowPerShare, 'calc', rows.cash);
        pad.label(t.discountFactor, 'calc', rows.discount);
        pad.label(t.present, 'total', rows.present);
        pad.set(rows.cash, 2, f`${base}`);
        for (let year = 1; year <= years; year++) {
            const column = first + year - 1;
            const c = letter(column);
            pad.set(rows.period, column, year, 'whole');
            pad.set(rows.growth, column, f`${a.growth}+($${terminal.cell[0]}$${terminal.cell.slice(1)}-${a.growth})*(${c}${rows.period}-1)/${years}`, 'percent');
            pad.set(rows.cash, column, { formula: `${letter(column - 1)}${rows.cash}*(1+${c}${rows.growth})` });
            pad.set(rows.discount, column, f`1/(1+${rate})^${c}${rows.period}`, 'factor');
            pad.set(rows.present, column, { formula: `${c}${rows.cash}*${c}${rows.discount}` }, 'money', 'total');
        }
        pad.row = rows.present + 2;

        const present = pad.entry(t.sumPresent, { formula: `SUM(${letter(first)}${rows.present}:${letter(last)}${rows.present})` });
        const end = pad.entry(t.terminalValue, f`${letter(last)}${rows.cash}*${factor}*(1+${terminal})/(${rate}-${terminal})`, 'money', 'calc', `× (1 + gₙ) ÷ (${equity ? 'Ke' : 'WACC'} − gₙ)`);
        const endPresent = pad.entry(t.terminalPresent, f`${end}/(1+${rate})^${years}`);
        const operations = pad.entry(t.operatingValue, f`IF(${base}>0,${present}+${endPresent},0)`, 'money', 'total');
        const perShare = (label: string, source: Ref, sign: string) => pad.entry(label, f`IF(${a.shares}>0,${sign}${source}*${BILLION}/${a.shares},0)`);
        const parts = [perShare(t.plusCash, a.cash, ''), perShare(t.plusInvestments, a.investments, ''), perShare(t.lessMinority, a.minority, '-')];
        if (!equity) parts.push(perShare(t.lessDebt, a.debt, '-'));
        const bridge = `SUM(${parts[0].cell}:${parts[parts.length - 1].cell})`;
        const value = pad.entry(`${t.equityValue} (${t.units.perShare})`, f`IF(AND(${a.dcfOn[key]}=1,${base}>0),MAX(0,${operations}+${bridge}),0)`, 'money', 'result');
        pad.entry(t.terminalShare, f`IF(${operations}>0,${endPresent}/${operations},0)`, 'percent');
        pad.gap();
        return { base, factor, bridge, rate, value };
    };
    const models = { fcfe: build('fcfe'), fcff: build('fcff') };

    pad.section(t.support);
    pad.heads([t.item, t.rate, ...Array.from({ length: years }, (_, i) => i + 1), t.growthFirst, t.growthTerminal, t.value], '0');
    /** One DCF on a single row, for a different rate or growth. */
    const lane = (key: DcfKey, label: string, rate: string, growth: string, terminal: string): Ref => {
        const { base, factor, bridge } = models[key];
        const row = pad.row++;
        const [g1, gn] = [last + 1, last + 2].map(column => `${letter(column)}${row}`);
        const from = `${letter(first)}${row}`;
        const to = `${letter(last)}${row}`;
        pad.label(label, 'calc', row);
        pad.set(row, 2, { formula: rate }, 'rate');
        for (let year = 1; year <= years; year++) {
            const before = year === 1 ? base.cell : `${letter(first + year - 2)}${row}`;
            pad.set(row, first + year - 1, { formula: `${before}*(1+$${g1}+($${gn}-$${g1})*${year - 1}/${years})` });
        }
        pad.set(row, last + 1, { formula: growth }, 'rate');
        pad.set(row, last + 2, { formula: `MAX(0,IF(${terminal}>=B${row},B${row}-0.01,${terminal}))` }, 'rate');
        return pad.set(row, last + 3, f`IF(AND(${a.dcfOn[key]}=1,${base}>0,B${row}>0),MAX(0,NPV(B${row},${from}:${to})+${to}*${factor}*(1+${gn})/(B${row}-${gn})/(1+B${row})^${years}+${bridge}),0)`, 'money', 'total');
    };
    const x = (ref: Ref) => f`${ref}`.formula;
    const scenario = Object.fromEntries((['fcfe', 'fcff'] as const).map(key => [key, Object.fromEntries(CASES.map(name => {
        const label = `${key.toUpperCase()} · ${t.cases[name]}`;
        const rate = x(models[key].rate), growth = x(a.growth), terminal = x(a.terminal);
        const ref = name === 'bear' ? lane(key, label, `MIN(0.35,${rate}+0.01)`, `MAX(-0.1,${growth}-0.02)`, `MAX(0,${terminal}-0.005)`)
            : name === 'bull' ? lane(key, label, `MAX(0.05,${rate}-0.01)`, `MIN(0.3,${growth}+0.02)`, `MIN(0.08,${terminal}+0.005)`)
                : lane(key, label, rate, growth, terminal);
        return [name, ref];
    }))])) as Record<DcfKey, Record<CaseKey, Ref>>;

    const shown: DcfKey | null = report.dcf.fcff.usable ? 'fcff' : report.dcf.fcfe.usable ? 'fcfe' : null;
    const grid = (axis: 'growth' | 'terminal') => (shown ? STEPS.map((rateStep, i) => (axis === 'growth' ? STEPS : TERMINAL_STEPS).map((step, j) => lane(
        shown, `${shown.toUpperCase()} · ${axis === 'growth' ? 'g₁' : 'gₙ'} ${i + 1}.${j + 1}`, `${x(models[shown].rate)}+${rateStep}`.replace('+-', '-'),
        axis === 'growth' ? `${x(a.growth)}+${step}`.replace('+-', '-') : x(a.growth),
        axis === 'terminal' ? `MAX(0,${x(a.terminal)}+${step})`.replace('+-', '-') : x(a.terminal),
    ))) : []);
    return { models, scenario, shown, growthGrid: grid('growth'), terminalGrid: grid('terminal') };
}

function multiplesSheet(book: ExcelJS.Workbook, report: Report, t: ReportText, a: Assumptions) {
    const pad = new Pad(book.addWorksheet(t.sheets.multiples), 5, [46, 20, 18, 18, 18]);
    const { f } = pad;
    pad.title(`${t.sheets.multiples} — ${report.symbol}`, t.legendFormula);
    const blend = (justified: Ref, peer: Ref) => f`IF(${justified}>0,IF(${peer}>0,0.6*${justified}+0.4*${peer},${justified}),${peer})`;

    pad.section('P/E');
    const peerPe = pad.entry(t.peerAdjusted, f`${a.pePeer}`, 'times');
    // Payout in each stage is 1 − g/ROE; g₁ for the projection years, then the stable rate.
    const ratio = f`((1+${a.growth})/(1+${a.ke}))`.formula;
    const stage1 = f`MAX(0,MIN(1,1-${a.growth}/${a.peRoe}))/(1+${a.ke})*IF(ABS(${ratio}-1)<0.000000001,${a.years},(1-${ratio}^${a.years})/(1-${ratio}))`.formula;
    const stage2 = f`MAX(0,MIN(1,1-${a.stable}/${a.peRoe}))*(1+${a.growth})^(${a.years}-1)*(1+${a.stable})/((${a.ke}-${a.stable})*(1+${a.ke})^${a.years})`.formula;
    const fairPe = pad.entry(t.justified, f`IF(AND(${a.peBlend}=1,${a.peRoe}>MAX(${a.growth},${a.stable}),${a.ke}>${a.stable}),MAX(0,MIN(40,${stage1}+${stage2})),0)`, 'times', 'calc', t.peNote);
    const pe = pad.entry(t.multipleUsed, blend(fairPe, peerPe), 'times', 'total', t.multipleNote);
    pad.entry(t.epsUsed, f`${a.epsUsed}`);
    const peValue = pad.entry(`${t.value} P/E (${t.units.perShare})`, f`MAX(0,${a.epsUsed}*${pe})`, 'money', 'result');
    pad.gap();

    pad.section('P/B');
    const fairPb = pad.entry(t.justified, f`IF(AND(${a.pbBlend}=1,${a.ke}>${a.stable}),MAX(0,MIN(8,(${a.pbRoe}-${a.stable})/(${a.ke}-${a.stable}))),0)`, 'times', 'calc', t.pbNote);
    const pb = pad.entry(t.multipleUsed, f`IF(AND(${a.pbBlend}=1,${a.pbPeer}>0),0.6*${fairPb}+0.4*${a.pbPeer},IF(${fairPb}>0,${fairPb},${a.pbPeer}))`, 'times', 'total', t.multipleNote);
    pad.entry(t.bvps, f`${a.bvps}`);
    const pbValue = pad.entry(`${t.value} P/B (${t.units.perShare})`, f`MAX(0,${a.bvps}*${pb})`, 'money', 'result');
    pad.gap();

    pad.section('Graham');
    const graham = pad.entry(`${t.value} Graham (${t.units.perShare})`, f`IF(AND(${a.eps}>0,${a.bvps}>0),SQRT(22.5*${a.eps}*${a.bvps}),0)`, 'money', 'result', t.grahamNote);
    pad.gap();

    if (report.peers.length) {
        pad.section(`${t.peers}: ${report.industry}`);
        if (report.peersCut) pad.note(t.peersCut);
        pad.heads([t.symbol, `${t.marketCap} (${t.units.billion})`, 'P/E', 'P/B', t.roe]);
        const from = pad.row;
        for (const peer of report.peers) {
            pad.label(peer.symbol);
            pad.set(pad.row, 2, peer.marketCap / BILLION, 'billion', 'data');
            pad.set(pad.row, 3, peer.pe > 0 ? peer.pe : null, 'times', 'data');
            pad.set(pad.row, 4, peer.pb > 0 ? peer.pb : null, 'times', 'data');
            pad.set(pad.row, 5, peer.roe || null, 'percent', 'data');
            pad.row++;
        }
        const to = pad.row - 1;
        pad.label(t.median, 'total');
        (['billion', 'times', 'times', 'percent'] as const).forEach((format, i) => {
            const c = letter(i + 2);
            pad.set(pad.row, i + 2, { formula: `IFERROR(MEDIAN(${c}${from}:${c}${to}),"")` }, format, 'total');
        });
        pad.row++;
    }
    return { justified_pe: peValue, justified_pb: pbValue, graham };
}

function financialsSheet(book: ExcelJS.Workbook, report: Report, t: ReportText) {
    const { history, kind } = report;
    const count = history.years.length;
    const pad = new Pad(book.addWorksheet(t.sheets.financials), count + 2, [46, ...history.years.map(() => 15), 16]);
    pad.title(`${t.sheets.financials} — ${report.symbol}`, `${t.units.billion}. ${t.source}`);
    const rows = new Map<LineKey, number>();
    const titles = { income: t.income, balance: t.balanceSheet, cashflow: t.cashflow };

    for (const [name, lines] of Object.entries(statementLines(kind)) as ['income' | 'balance' | 'cashflow', ReturnType<typeof statementLines>['income']][]) {
        const present = lines.filter(line => history[name].some(row => lineValue(row, line)));
        if (!present.length) continue;
        pad.section(titles[name]);
        pad.heads([t.units.billion, ...history.years, t.change], '0');
        for (const line of present) {
            const style = line.level === 'total' ? 'total' : 'data';
            rows.set(line.label, pad.row);
            pad.label(t.lines[line.label], style);
            history[name].forEach((source, i) => {
                const value = lineValue(source, line);
                const ref = pad.set(pad.row, i + 2, value === null ? null : value / BILLION, 'billion', style);
                pad.sheet.getCell(ref.cell).font = { name: FONT, size: 10, bold: style === 'total', color: { argb: BLUE } };
            });
            if (count > 1) {
                const [before, now] = [`${letter(count)}${pad.row}`, `${letter(count + 1)}${pad.row}`];
                pad.set(pad.row, count + 2, { formula: `IFERROR((${now}-${before})/ABS(${before}),"")` }, 'change');
            }
            pad.row++;
        }
        pad.gap();
    }

    if (rows.size) {
        pad.section(t.ratioTitle);
        pad.heads(['', ...history.years], '0');
        for (const ratio of ratiosOf(kind)) {
            pad.label(t.ratios[ratio.label]);
            history.years.forEach((_, i) => {
                const formula = fillRatio(ratio.formula, i, (line, year) => (year < 0 ? null : rows.has(line) ? `${letter(year + 2)}${rows.get(line)}` : '0'));
                if (formula) pad.set(pad.row, i + 2, { formula: `IFERROR(${formula},"")` }, ratio.format === 'percent' ? 'percent' : 'times');
            });
            pad.row++;
        }
    }
    const lastYear = letter(count + 1);
    const balance = ['assets', 'liabilities', 'equity'].map(line => rows.get(line as LineKey));
    return balance.every(Boolean) && report.history.balance[count - 1]?.bsa53 != null
        ? balance.map(row => ({ sheet: pad.sheet.name, cell: `${lastYear}${row}` })) : null;
}

function summarySheet(pad: Pad, report: Report, t: ReportText, a: Assumptions, dcf: Dcf, multiples: ReturnType<typeof multiplesSheet>) {
    const { f } = pad;
    const verdicts = translations[report.lang].detail.valuationTab;
    const values: Record<ModelKey, Ref> = { fcfe: dcf.models.fcfe.value, fcff: dcf.models.fcff.value, ...multiples };
    pad.title(`${t.title} — ${report.symbol}`, `${report.name}  ·  ${report.industry}`);

    pad.section(t.fair);
    const fairRow = pad.row++;
    const price = pad.entry(`${t.price} (${t.units.vnd})`, f`${a.price}`);
    const fair = pad.ref(fairRow, 2);
    const upside = pad.entry(t.upside, f`IF(AND(${price}>0,${fair}>0),${fair}/${price}-1,"")`, 'change', 'total');
    const { strongBuy, accumulate, sell } = VERDICT_LIMITS;
    pad.entry(t.verdict, f`IF(${upside}="","${t.noValue}",IF(ROUND(${upside},6)>=${strongBuy},"${verdicts.strongBuy}",IF(ROUND(${upside},6)>=${accumulate},"${verdicts.accumulate}",IF(ROUND(${upside},6)<=${sell},"${verdicts.sell}","${verdicts.hold}"))))`, 'text', 'total');
    if (report.coverage.low) pad.note(t.lowCoverage);
    else if (report.coverage.wide) pad.note(t.wideSpread);
    pad.gap();

    pad.section(t.byModel);
    pad.heads([t.model, `${t.value} (${t.units.vnd})`, `${t.weight} (%)`, t.share, t.contribution, t.upside, t.status]);
    const start = pad.row;
    const end = start + report.lines.length - 1;
    for (const line of report.lines) {
        const r = pad.row;
        pad.label(t.models[line.key]);
        pad.set(r, 2, f`${values[line.key]}`);
        pad.set(r, 3, f`${a.weights[line.key]}`, 'times');
        // Models without a value give their weight to the others.
        const active = report.lines.map((_, i) => `IF(B${start + i}>0,C${start + i},0)`).join('+');
        pad.set(r, 4, { formula: `IFERROR(IF(B${r}>0,C${r}/(${active}),0),0)` }, 'percent');
        pad.set(r, 5, { formula: `B${r}*D${r}` });
        pad.set(r, 6, f`IF(AND(${price}>0,B${r}>0),B${r}/${price}-1,"")`, 'change');
        pad.set(r, 7, { formula: `IF(B${r}>0,IF(C${r}>0,"${t.used}","${t.noWeight}"),"${line.applicable ? t.noData : t.notApplicable}")` }, 'text');
        pad.row++;
    }
    pad.label(t.total, 'total');
    pad.set(pad.row, 2, null, 'money', 'total');
    pad.set(pad.row, 3, { formula: `SUM(C${start}:C${end})` }, 'times', 'total');
    pad.set(pad.row, 4, { formula: `SUM(D${start}:D${end})` }, 'percent', 'total');
    pad.set(pad.row, 5, { formula: `SUM(E${start}:E${end})` }, 'money', 'total');
    pad.label(`${t.fair} (${t.units.vnd})`, 'result', fairRow);
    pad.set(fairRow, 2, { formula: `E${pad.row}` }, 'money', 'result');
    pad.row += 2;

    pad.section(t.scenarios);
    pad.heads([t.units.perShare, ...CASES.map(name => t.cases[name])]);
    const multipleRow = pad.row;
    for (const field of ['peFactor', 'pbFactor'] as const) {
        pad.label(`${field === 'peFactor' ? 'P/E' : 'P/B'} · ${t.caseMultiple}`);
        report.cases.forEach((entry, i) => pad.set(pad.row, i + 2, entry[field], 'times', 'input'));
        pad.row++;
    }
    const caseStart = pad.row;
    for (const line of report.lines) {
        pad.label(t.models[line.key]);
        CASES.forEach((name, i) => {
            const factor = `${letter(i + 2)}${multipleRow + (line.key === 'justified_pb' ? 1 : 0)}`;
            const value = line.key === 'fcfe' || line.key === 'fcff' ? f`${dcf.scenario[line.key][name]}`
                : line.key === 'graham' ? f`${values.graham}` : f`${values[line.key]}*${factor}`;
            pad.set(pad.row, i + 2, value);
        });
        pad.row++;
    }
    pad.label(t.fair, 'result');
    const caseRow = pad.row++;
    pad.label(t.upside);
    CASES.forEach((_, i) => {
        const c = letter(i + 2);
        pad.set(caseRow, i + 2, { formula: `SUMPRODUCT(${c}${caseStart}:${c}${caseRow - 1},$D$${start}:$D$${end})` }, 'money', 'result');
        pad.set(pad.row, i + 2, f`IF(AND(${price}>0,${c}${caseRow}>0),${c}${caseRow}/${price}-1,"")`, 'change');
    });
    pad.row += 2;

    pad.section(`${t.sensitivity}${dcf.shown ? `: ${t.models[dcf.shown]}` : ''}`);
    if (!dcf.shown) pad.note(t.noDcf);
    else {
        const rate = dcf.models[dcf.shown].rate;
        const name = dcf.shown === 'fcfe' ? 'Ke' : 'WACC';
        const table = (note: string, grid: Ref[][], axis: Ref, steps: number[], symbol: string) => {
            pad.note(note);
            const head = pad.row;
            pad.heads([`${name} ↓   ${symbol} →`, ...steps.map(() => '')]);
            steps.forEach((step, j) => pad.set(head, j + 2, f`MAX(${symbol === 'gₙ' ? 0 : -1},${axis}+${step})`, 'rate', 'total'));
            grid.forEach((row, i) => {
                const label = pad.set(pad.row, 1, f`${rate}+${STEPS[i]}`, 'rate', 'total');
                pad.sheet.getCell(label.cell).alignment = { horizontal: 'left' };
                row.forEach((ref, j) => pad.set(pad.row, j + 2, f`${ref}`, 'money', i === 2 && j === 2 ? 'total' : 'calc'));
                pad.row++;
            });
            pad.gap();
        };
        table(t.sensitivityGrowth, dcf.growthGrid, a.growth, STEPS, 'g₁');
        table(t.sensitivityTerminal, dcf.terminalGrid, a.terminal, TERMINAL_STEPS, 'gₙ');
    }
    return { fair };
}

function coverSheet(pad: Pad, report: Report, t: ReportText, a: Assumptions, fair: Ref, balance: Ref[] | null) {
    const { sheet, f } = pad;
    const font = (size: number, extra: Partial<ExcelJS.Font> = {}) => ({ name: FONT, size, ...extra });
    pad.title('quanganh.org');
    sheet.views = [{ showGridLines: false }];
    pad.label(`${report.symbol} — ${t.title}`);
    sheet.getCell(pad.row, 1).font = font(20, { bold: true, color: { argb: NAVY } });
    sheet.getCell(pad.row, 1).alignment = { wrapText: false };
    sheet.getRow(pad.row++).height = 32;
    pad.label(report.name);
    sheet.getCell(pad.row, 1).alignment = { wrapText: false };
    pad.row++;
    pad.note(`${t.prepared}: ${report.date.toLocaleDateString(locales[report.lang])}`);
    pad.gap();

    pad.section(t.contents);
    for (const key of ['summary', 'assumptions', 'dcf', 'multiples', 'financials'] as const) {
        const name = t.sheets[key];
        const link = sheet.getCell(pad.row, 1);
        link.value = { text: name, hyperlink: `#'${name}'!A1` };
        link.font = font(10, { color: { argb: BLUE }, underline: true });
        pad.note(t.sheetHints[key], pad.row++, 2);
    }
    pad.gap();

    pad.section(t.checks);
    const check = (label: string, test: string, failed = t.error) => {
        pad.label(label);
        pad.set(pad.row, 2, { formula: `IF(${test},"${t.ok}","${failed}")` }, 'text', 'total');
        pad.row++;
    };
    const from = pad.row;
    if (report.fair > 0) check(t.checkWeights, f`ABS(${a.weightTotal}-100)<0.01`.formula);
    check(t.checkPrice, f`${a.price}>0`.formula);
    check(t.checkGrowth, f`AND(${a.terminal}<${a.ke},${a.terminal}<${a.wacc})`.formula);
    if (balance) check(t.checkBalance, f`ABS(${balance[0]}-${balance[1]}-${balance[2]})<=MAX(1,${balance[0]}*0.001)`.formula);
    check(t.checkMatch, f`ABS(${fair}-${report.fair})<1`.formula, t.edited);
    sheet.addConditionalFormatting({
        ref: `B${from}:B${pad.row - 1}`,
        rules: [
            { type: 'cellIs', operator: 'equal', formulae: [`"${t.error}"`], priority: 1, style: { font: { color: { argb: 'C00000' }, bold: true } } },
            { type: 'cellIs', operator: 'equal', formulae: [`"${t.ok}"`], priority: 2, style: { font: { color: { argb: '00804A' }, bold: true } } },
        ],
    });
    pad.gap();

    pad.section(t.legend);
    [[t.legendInput, BLUE], [t.legendFormula, '000000']].forEach(([text, color]) => {
        pad.label(text);
        sheet.getCell(pad.row, 1).font = font(10, { color: { argb: color } });
        pad.row++;
    });
    pad.gap();
    for (const text of [t.source, t.disclaimer]) {
        sheet.mergeCells(pad.row, 1, pad.row, 3);
        const cell = sheet.getCell(pad.row, 1);
        cell.value = text;
        cell.font = font(9, { italic: true, color: { argb: MUTED } });
        cell.alignment = { wrapText: true, vertical: 'top' };
        sheet.getRow(pad.row++).height = 28;
    }
}

export function buildWorkbook(report: Report): ExcelJS.Workbook {
    const t = reportText[report.lang];
    const book = new ExcelJS.Workbook();
    book.creator = 'quanganh.org';
    book.created = report.date;
    book.calcProperties.fullCalcOnLoad = true;
    book.views = [{ x: 0, y: 0, width: 16000, height: 10000, firstSheet: 0, activeTab: 0, visibility: 'visible' }];

    // Sheets show in the order they are added, but results come last in the build.
    const cover = new Pad(book.addWorksheet(t.sheets.cover), 3, [52, 30, 34]);
    const summary = new Pad(book.addWorksheet(t.sheets.summary), 7, [44, 18, 15, 15, 16, 16, 34]);
    const a = assumptionsSheet(book, report, t);
    const dcf = dcfSheet(book, report, t, a);
    const multiples = multiplesSheet(book, report, t, a);
    const balance = financialsSheet(book, report, t);
    const { fair } = summarySheet(summary, report, t, a, dcf, multiples);
    coverSheet(cover, report, t, a, fair, balance);
    fillResults(book);
    return book;
}
