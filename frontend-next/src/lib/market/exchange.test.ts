import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { test } from 'node:test';
import vm from 'node:vm';
import ts from 'typescript';

const filename = path.join(process.cwd(), 'src/lib/market/exchange.ts');
const sandbox = { exports: {} };
vm.runInNewContext(ts.transpileModule(fs.readFileSync(filename, 'utf8'), {
    compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022 },
}).outputText, { exports: sandbox.exports, Date });
const { hnxPhase, currentExchange } = sandbox.exports as typeof import('./exchange');

test('HNX phases switch at midnight in Vietnam', () => {
    assert.equal(hnxPhase(new Date('2026-12-23T16:59:59Z')), 'open');
    assert.equal(hnxPhase(new Date('2026-12-23T17:00:00Z')), 'halted');
    assert.equal(hnxPhase(new Date('2026-12-27T16:59:59Z')), 'halted');
    assert.equal(hnxPhase(new Date('2026-12-27T17:00:00Z')), 'merged');
});

test('only HNX shares are remapped, and only after the merger', () => {
    assert.equal(currentExchange('HNX', 'halted'), 'HNX');
    assert.equal(currentExchange('HNX', 'merged'), 'HOSE');
    assert.equal(currentExchange('UPCOM', 'merged'), 'UPCOM');
    assert.equal(currentExchange(undefined, 'merged'), '');
});
