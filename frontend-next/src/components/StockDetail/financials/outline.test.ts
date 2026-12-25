import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import ts from 'typescript';

const source = fs.readFileSync(path.resolve(process.cwd(), 'src/components/StockDetail/financials/outline.ts'), 'utf8');
const loaded = { exports: {} };
new Function('module', 'exports', ts.transpileModule(source, {
    compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022 },
}).outputText)(loaded, loaded.exports);
const { outline } = loaded.exports as typeof import('./outline');

const line = (key: string, indent: number) => ({ key, label: key, indent });
const layout = [line('', 0), line('a', 2), line('b', 4), line('empty', 4), line('c', 0), line('', 0), line('none', 2)];
const periods = [{ b: 5, c: 1 }, { c: 2 }];
const ids = (...opened: number[]) => outline(layout, periods, new Set(opened)).rows.map(row => row.id).join();

// A heading stays while anything below it has data; empty lines and empty groups go.
assert.equal(ids(), '0,4');
assert.equal(ids(0), '0,1,4');
assert.equal(ids(0, 1), '0,1,2,4');
assert.equal(ids(1), '0,4');
const { rows, all } = outline(layout, periods, new Set([0]));
assert.equal([...all].sort().join(), '0,1');
assert.equal(rows.map(row => String(row.open)).join(), 'true,false,undefined');
