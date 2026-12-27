import { evaluate } from './calc';
import { num, type CompanyKind, type History, type Row } from './model';
import type { ReportText } from './text';

type Statement = 'income' | 'balance' | 'cashflow';
export type LineKey = keyof ReportText['lines'];
export type RatioKey = keyof ReportText['ratios'];

/** One statement line. `codes`: the first VCI field with a value is used. */
export interface Line { label: LineKey; codes: string[]; level: 'item' | 'total' }
export interface Ratio { label: RatioKey; formula: string; format: 'percent' | 'times' }

const item = (label: LineKey, ...codes: string[]): Line => ({ label, codes, level: 'item' });
const total = (label: LineKey, ...codes: string[]): Line => ({ label, codes, level: 'total' });

const PROFIT = [total('pretax', 'isa16'), item('tax', 'isa19'), total('netProfit', 'isa20'), total('parentProfit', 'isa22', 'isa20')];

const INCOME: Record<CompanyKind, Line[]> = {
    general: [
        total('revenue', 'isa3', 'isa1'), item('costOfSales', 'isa4'), total('grossProfit', 'isa5'), item('financeIncome', 'isa6'),
        item('financeCost', 'isa7'), item('interest', 'isa8'), item('associates', 'isa102', 'isa15'), item('selling', 'isa9'), item('admin', 'isa10'),
        total('operatingProfit', 'isa11'), item('otherProfit', 'isa14'), ...PROFIT,
    ],
    bank: [
        item('interestIncome', 'isb25'), item('interestPaid', 'isb26'), total('netInterest', 'isb27'), item('fees', 'isb30'), item('fx', 'isb31'),
        item('trading', 'isb32'), item('investmentGains', 'isb33'), item('otherProfit', 'isb36'), item('dividendIncome', 'isb37'),
        total('operatingIncome', 'isb38'), item('operatingCost', 'isb39'), total('preProvision', 'isb40'), item('provision', 'isb41'), ...PROFIT,
    ],
    insurance: [
        total('insuranceRevenue', 'isi64'), item('claims', 'isi111'), item('financeIncome', 'isa6'), item('financeCost', 'isa7'),
        item('selling', 'isa9'), item('admin', 'isa10'), ...PROFIT,
    ],
};

const EQUITY = [total('liabilities', 'bsa54'), total('equity', 'bsa78'), item('minority', 'bsa210')];
const BALANCE: Record<CompanyKind, Line[]> = {
    general: [
        item('cash', 'bsa2'), item('shortInvestments', 'bsa5'), item('receivables', 'bsa8'), item('inventory', 'bsa15'), total('currentAssets', 'bsa1'),
        item('fixedAssets', 'bsa29'), item('longInvestments', 'bsa43'), total('longAssets', 'bsa23'), total('assets', 'bsa53'),
        item('shortDebt', 'bsa56'), total('currentLiabilities', 'bsa55'), item('longDebt', 'bsa71'), total('longLiabilities', 'bsa67'), ...EQUITY,
    ],
    bank: [
        item('cash', 'bsa2'), item('centralBank', 'bsb97'), item('interbankAssets', 'bsb98'), item('loans', 'bsb103'), item('securities', 'bsb106'),
        total('assets', 'bsa53'), item('interbankDebt', 'bsb112'), item('deposits', 'bsb113'), item('bonds', 'bsb116'), ...EQUITY,
    ],
    insurance: [
        item('cash', 'bsa2'), item('shortInvestments', 'bsa5'), item('longInvestments', 'bsa43'), total('assets', 'bsa53'), ...EQUITY,
    ],
};

const CASHFLOW: Line[] = [
    item('depreciation', 'cfa2'), total('operatingCash', 'cfa18'), item('capex', 'cfa19'), item('disposals', 'cfa20'), item('incomeReceived', 'cfa25'),
    total('investingCash', 'cfa26'), item('borrowed', 'cfa29'), item('repaid', 'cfa30'), item('dividends', 'cfa32'), total('financingCash', 'cfa34'),
    total('cashChange', 'cfa35'),
];
const FINANCIAL_CASHFLOW = CASHFLOW.filter(line => ['operatingCash', 'capex', 'investingCash', 'dividends', 'financingCash', 'cashChange'].includes(line.label));

// {line} is this year's value and {line-1} the year before. Costs are negative in the source.
const COMMON: Ratio[] = [
    { label: 'roe', formula: '{parentProfit}/({equity}-{minority})', format: 'percent' },
    { label: 'roa', formula: '{netProfit}/{assets}', format: 'percent' },
];
const RATIOS: Record<CompanyKind, Ratio[]> = {
    general: [
        { label: 'revenueGrowth', formula: '{revenue}/{revenue-1}-1', format: 'percent' },
        { label: 'profitGrowth', formula: 'IF({parentProfit-1}>0,{parentProfit}/{parentProfit-1}-1,"")', format: 'percent' },
        { label: 'grossMargin', formula: '{grossProfit}/{revenue}', format: 'percent' },
        { label: 'ebitMargin', formula: '({pretax}-{interest})/{revenue}', format: 'percent' },
        { label: 'netMargin', formula: '{parentProfit}/{revenue}', format: 'percent' },
        ...COMMON,
        { label: 'debtToEquity', formula: '({shortDebt}+{longDebt})/{equity}', format: 'times' },
        { label: 'currentRatio', formula: '{currentAssets}/{currentLiabilities}', format: 'times' },
        { label: 'interestCover', formula: '({pretax}-{interest})/-{interest}', format: 'times' },
        { label: 'cashConversion', formula: 'IF({netProfit}>0,{operatingCash}/{netProfit},"")', format: 'times' },
    ],
    bank: [
        { label: 'incomeGrowth', formula: '{operatingIncome}/{operatingIncome-1}-1', format: 'percent' },
        { label: 'profitGrowth', formula: 'IF({parentProfit-1}>0,{parentProfit}/{parentProfit-1}-1,"")', format: 'percent' },
        { label: 'costToIncome', formula: '-{operatingCost}/{operatingIncome}', format: 'percent' },
        { label: 'creditCost', formula: '-{provision}/{loans}', format: 'percent' },
        ...COMMON,
        { label: 'loanToDeposit', formula: '{loans}/{deposits}', format: 'percent' },
        { label: 'equityToAssets', formula: '{equity}/{assets}', format: 'percent' },
    ],
    insurance: [
        { label: 'revenueGrowth', formula: '{insuranceRevenue}/{insuranceRevenue-1}-1', format: 'percent' },
        { label: 'profitGrowth', formula: 'IF({parentProfit-1}>0,{parentProfit}/{parentProfit-1}-1,"")', format: 'percent' },
        ...COMMON,
        { label: 'equityToAssets', formula: '{equity}/{assets}', format: 'percent' },
    ],
};

export function statementLines(kind: CompanyKind): Record<Statement, Line[]> {
    return { income: INCOME[kind], balance: BALANCE[kind], cashflow: kind === 'general' ? CASHFLOW : FINANCIAL_CASHFLOW };
}
export const ratiosOf = (kind: CompanyKind) => RATIOS[kind];

/** The sales line that stands for size: revenue, a bank's operating income, or insurance revenue. */
export const topLine = (kind: CompanyKind): LineKey => (kind === 'bank' ? 'operatingIncome' : kind === 'insurance' ? 'insuranceRevenue' : 'revenue');

export function lineValue(row: Row, line: Line): number | null {
    const code = line.codes.find(key => num(row[key]) !== 0) ?? line.codes.find(key => row[key] != null);
    return code ? num(row[code]) : null;
}

/** Replaces {line} and {line-1} in a ratio; returns null when the ratio needs a year that is not there. */
export function fillRatio(formula: string, year: number, cell: (label: LineKey, year: number) => string | null): string | null {
    let missing = false;
    const filled = formula.replace(/\{(\w+?)(-1)?\}/g, (_, label: LineKey, before?: string) => {
        const text = cell(label, before ? year - 1 : year);
        if (text === null) missing = true;
        return text ?? '0';
    });
    return missing ? null : filled;
}

/** Statement values and ratios as numbers, for the PDF. */
export function readStatements(kind: CompanyKind, history: History) {
    const values = new Map<LineKey, (number | null)[]>();
    for (const [name, lines] of Object.entries(statementLines(kind)) as [Statement, Line[]][]) {
        for (const line of lines) values.set(line.label, history[name].map(row => lineValue(row, line)));
    }
    const line = (label: LineKey) => values.get(label) ?? history.years.map(() => null);
    const ratio = (label: RatioKey) => {
        const found = RATIOS[kind].find(entry => entry.label === label);
        return history.years.map((_, year) => {
            const formula = found && fillRatio(found.formula, year, (key, y) => (y < 0 ? null : `(${line(key)[y] ?? 0})`));
            const value = formula ? evaluate(formula, () => []) : null;
            return typeof value === 'number' ? value : null;
        });
    };
    return { line, ratio };
}
