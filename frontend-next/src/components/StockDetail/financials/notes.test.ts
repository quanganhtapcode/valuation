import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { test } from 'node:test';
import vm from 'node:vm';
import ts from 'typescript';

const load = (file: string, require?: (id: string) => unknown) => {
    const exports = {};
    const source = fs.readFileSync(path.join(process.cwd(), 'src/components/StockDetail/financials', file), 'utf8');
    vm.runInNewContext(ts.transpileModule(source, {
        compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022 },
    }).outputText, { exports, require });
    return exports;
};
const sections = load('sections.ts');
const { specialNotes } = load('notes.ts', () => sections) as typeof import('./notes');
const format = load('format.ts', () => ({ formatNumber: String })) as typeof import('./format');

test('notes follow the fields a company reports', () => {
    assert.equal(specialNotes([{ noc102: 5e9 }], 'vi'), null);
    assert.equal(specialNotes([{ nos446: 0 }], 'vi'), null);
    assert.equal(specialNotes([{ nos446: 5e9 }], 'en')?.[1].rows[0].label, 'Margin loans');
    assert.equal(specialNotes([{ noi150: 5e9 }], 'vi')?.[0].title, 'Phí bảo hiểm gốc');
});

test('a full year is labelled with the year alone', () => {
    assert.equal(format.renderPeriod({ year: 2025, quarter: 0 }).label, '2025');
    assert.equal(format.renderPeriod({ year: 2025, quarter: 4 }).label, 'Q4/2025');
});
