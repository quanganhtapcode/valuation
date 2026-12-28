import assert from 'node:assert/strict';
import fs from 'node:fs';
import { createRequire } from 'node:module';
import path from 'node:path';
import { test } from 'node:test';
import vm from 'node:vm';
import ts from 'typescript';

const root = path.join(process.cwd(), 'src');
const loaded = new Map<string, Record<string, unknown>>();

/** Loads a source file and its local imports; packages come from node_modules. */
function load(file: string): Record<string, unknown> {
    const known = loaded.get(file);
    if (known) return known;
    const mod = { exports: {} as Record<string, unknown> };
    loaded.set(file, mod.exports);
    const code = ts.transpileModule(fs.readFileSync(file, 'utf8'), {
        compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022, esModuleInterop: true },
    }).outputText;
    const local = (name: string) => {
        if (!name.startsWith('@/') && !name.startsWith('.')) return createRequire(file)(name);
        const base = name.startsWith('@/') ? path.join(root, name.slice(2)) : path.resolve(path.dirname(file), name);
        const found = [`${base}.ts`, `${base}.tsx`, path.join(base, 'index.ts')].find(entry => fs.existsSync(entry));
        if (!found) throw new Error(`Cannot find ${name}`);
        return load(found);
    };
    vm.runInNewContext(code, { module: mod, exports: mod.exports, require: local, process, console, URL, Intl, Date, Headers });
    return mod.exports;
}

const { dcfValue, buildReport } = load(path.join(root, 'lib/stock/report/model.ts')) as unknown as typeof import('./model');
const { verdictOf, weightedValuation } = load(path.join(root, 'lib/stock/valuationModels.ts')) as unknown as typeof import('../valuationModels');
const { currentResearch } = load(path.join(root, 'lib/stock/report/research.ts')) as unknown as typeof import('./research');

test('DCF with constant growth equals the Gordon formula plus the equity bridge', () => {
    const value = dcfValue({ base: 100, growth: 0.03, rate: 0.13, terminal: 0.03, years: 5, factor: 1, bridge: 50 });
    assert.ok(Math.abs(value - (100 * 1.03 / 0.1 + 50)) < 1e-6);
    assert.equal(dcfValue({ base: -1, growth: 0.03, rate: 0.13, terminal: 0.03, years: 5, factor: 1, bridge: 50 }), 0);
});

test('verdict limits are shared by the page and both reports', () => {
    assert.equal(verdictOf(115, 100), 'strongBuy');
    assert.equal(verdictOf(105, 100), 'accumulate');
    assert.equal(verdictOf(100, 100), 'hold');
    assert.equal(verdictOf(90, 100), 'sell');
    assert.equal(verdictOf(0, 100), null);
});

test('weights total 100 and models without a value are left out', () => {
    const report = buildReport({
        symbol: 'AAA', name: '', lang: 'en', weights: { justified_pe: 30, justified_pb: 30 }, date: new Date(),
        history: { income: [], balance: [], cashflow: [], years: [] },
        result: { success: true, valuations: { fcfe: 999, justified_pe: 100, justified_pb: 200 }, inputs: { current_price: 100 } } as never,
    });
    assert.equal(report.lines.reduce((sum, line) => sum + line.weight, 0), 100);
    assert.equal(report.fair, 150);
});

const words = { vi: 'Mẫu', en: 'Sample', cn: '示例' };
const entries = Array.from({ length: 3 }, () => ({ driver: 'margin', watch: words, title: words, text: words, sources: [{ publisher: 'ABC', title: 'Report', url: 'https://example.org' }] }));

test('research is used only for its own symbol and while it is recent', () => {
    const research = { symbol: 'AAA', asOf: '2026-12-27', points: entries, risks: entries };
    assert.ok(currentResearch(research, 'AAA', new Date('2027-01-10')));
    assert.equal(currentResearch(research, 'BBB', new Date('2027-01-10')), null);
    assert.equal(currentResearch(research, 'AAA', new Date('2027-08-10')), null);
    assert.equal(currentResearch({ ...research, points: [{}] }, 'AAA', new Date('2027-01-10')), null);
});

test('research uses Vietnam calendar days and rejects incomplete or invalid records', () => {
    const today = new Date('2026-12-26T17:00:00Z');
    const data = { symbol: 'AAA', points: entries, risks: entries, asOf: '2026-12-27' };
    assert.ok(currentResearch(data, 'AAA', today));
    assert.equal(currentResearch(data, 'AAA', new Date(today.getTime() - 1)), null);
    assert.ok(currentResearch(data, 'AAA', new Date(today.getTime() + 181 * 86400000 - 1)));
    assert.equal(currentResearch(data, 'AAA', new Date(today.getTime() + 181 * 86400000)), null);
    for (const change of [
        { points: [{ ...entries[0], driver: 'profit' }, ...entries.slice(1)] },
        { points: [{ ...entries[0], watch: { vi: '' } }, ...entries.slice(1)] },
        { asOf: '2026-11-31' }, { risks: undefined }, { risks: [null, null, null] },
        { points: [{ ...entries[0], text: { vi: 'abc' } }, ...entries.slice(1)] },
        { risks: [{ ...entries[0], sources: [] }, ...entries.slice(1)] },
    ]) assert.equal(currentResearch({ ...data, ...change }, 'AAA', today), null);
});

const { valuationBridge } = load(path.join(root, 'lib/stock/report/thesis.ts')) as unknown as typeof import('./thesis');

test('sensitivity changes only the selected multiple contribution, excluding unweighted DCF', () => {
    const report = buildReport({
        symbol: 'AAA', name: '', lang: 'en', weights: { justified_pe: 30, justified_pb: 70 }, date: new Date(),
        history: { income: [], balance: [], cashflow: [], years: [] },
        result: {
            success: true, valuations: { fcfe: 300, justified_pe: 100, justified_pb: 200 },
            inputs: { current_price: 100, bvps: 100, growth_suggestion: { used: 0.1 } },
            export: { calculation: { justified_pe: { eps_metric_used: 10, pe_used: 10 }, justified_pb: { pb_used: 2 } } },
        } as never,
    });
    const bridge = valuationBridge(report);
    assert.equal(bridge.notes.length, 2);
    assert.match(bridge.stresses[0], /EPS.*170.*167/);
    assert.match(bridge.stresses[1], /BVPS.*170.*156/);
});

test('DCF separates suggested and applied growth and checks the recalculated base', () => {
    const report = buildReport({
        symbol: 'AAA', name: '', lang: 'en', weights: { fcfe: 100 }, date: new Date(),
        history: { income: [], balance: [], cashflow: [], years: [] },
        result: {
            success: true, valuations: { fcfe: 1030 },
            inputs: { current_price: 100, growth_suggestion: { used: 0.10445, historical_used: 0.089, analyst_profit_growth: 0.115 }, eps_growth_3y: { cagr: 0.089 } },
            fcfe_details: { base_cashflow_per_share: 100, annual_growth: 0.03, terminal_growth: 0.03, discount_rate: 0.13, projection_years: 5 },
        } as never,
    });
    const bridge = valuationBridge(report);
    assert.match(bridge.notes[0], /60%.*40%.*10.45%.*3.00%/);
    assert.equal(bridge.stresses.length, 1);
    report.dcf.fcfe.input.base = 0;
    assert.equal(valuationBridge(report).stresses.length, 0);
});

test('a scenario that wipes out a model keeps its original weight', () => {
    const weights = { fcff: 50, justified_pe: 50 };
    const values = { fcff: 0, justified_pe: 100 };
    assert.equal(weightedValuation(values, weights), 100);
    assert.equal(weightedValuation(values, weights, true), 50);
});
