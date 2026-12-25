import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import ts from 'typescript';

const source = fs.readFileSync(path.resolve(process.cwd(), 'src/components/StockDetail/financials/format.ts'), 'utf8');
const loaded = { exports: {} };
new Function('module', 'exports', 'require', ts.transpileModule(source, {
    compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022 },
}).outputText)(loaded, loaded.exports, () => ({
    formatNumber: (value: number, options: Intl.NumberFormatOptions) => value.toLocaleString('en-US', options),
}));
const { cellText } = loaded.exports as typeof import('./format');

const row = { year: 2025, isa1: 1_234_500_000_000, isa23: 4075, nob151: 0.1194, small: 2_000_000 };
assert.equal(cellText(row, { key: 'isa1' }, 1e9, true), '1,235');
assert.equal(cellText(row, { key: 'isa23', unit: 'number' }, 1e9, true), '4,075');
assert.equal(cellText(row, { key: 'nob151', unit: 'percent' }, 1e9, true), '11.9%');
assert.equal(cellText(row, { key: 'small' }, 1e9, true), '<0.01');
// Unreported lines are 0 from 2018 on, unknown before, and headings stay empty.
assert.equal(cellText(row, { key: '0' }, 1e9, true), '0');
assert.equal(cellText({ year: 2010 }, { key: 'isa1' }, 1e9, true), '-');
assert.equal(cellText(row, { key: '' }, 1e9, true), '');
