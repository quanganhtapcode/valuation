import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { test } from 'node:test';
import vm from 'node:vm';
import ts from 'typescript';

const source = fs.readFileSync(path.join(process.cwd(), 'src/lib/market/indicators.ts'), 'utf8');
const sandbox = { exports: {} };
vm.runInNewContext(ts.transpileModule(source, {
    compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022 },
}).outputText, { exports: sandbox.exports });
const { sma, ema, bollinger, rsi, macd } = sandbox.exports as typeof import('./indicators');

const points = (values: number[]) => values.map((value, time) => ({ time, value }));
const show = (rows: { time: number; value: number }[]) => rows.map(row => `${row.time}:${row.value.toFixed(2)}`).join(' ');

test('averages start once the window is full', () => {
    assert.equal(show(sma(points([1, 2, 3, 4, 8]), 3)), '2:2.00 3:3.00 4:5.00');
    assert.equal(show(ema(points([1, 2, 3, 4, 8]), 3)), '2:2.00 3:3.00 4:5.50');
    assert.equal(sma(points([1, 2]), 3).length + ema(points([1, 2]), 3).length, 0);
});

test('bollinger bands sit two standard deviations from the average', () => {
    const bands = bollinger(points([2, 4, 4, 4, 5, 5, 7, 9]), 8);
    assert.equal([bands.upper, bands.middle, bands.lower].map(show).join(' '), '7:9.00 7:5.00 7:1.00');
});

// Closes and results from the widely published StockCharts RSI worksheet.
test('rsi matches the published Wilder example', () => {
    const closes = [44.3389, 44.0902, 44.1497, 43.6124, 44.3278, 44.8264, 45.0955, 45.4245, 45.8433, 46.0826, 45.8931, 46.0328, 45.6140, 46.2820, 46.2820, 46.0028];
    assert.equal(show(rsi(points(closes))), '14:70.53 15:66.32');
    assert.equal(show(rsi(points([5, 5, 5]), 2)), '2:50.00');
});

test('macd lines share dates and the histogram is their gap', () => {
    const { line, signal, histogram } = macd(points(Array.from({ length: 60 }, (_, day) => 100 + day)));
    assert.equal([line[0].time, signal[0].time, histogram[0].time].join(), '25,33,33');
    assert.equal(line.at(-1)!.value.toFixed(2), '7.00');
    assert.equal(histogram.at(-1)!.value.toFixed(2), '0.00');
    assert.equal(macd(points([1, 2, 3])).line.length, 0);
});
