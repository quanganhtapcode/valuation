import { AsyncLocalStorage } from 'node:async_hooks';
import fs from 'node:fs';
import { createRequire } from 'node:module';
import { fileURLToPath } from 'node:url';
import vm from 'node:vm';
import ts from 'typescript';

globalThis.AsyncLocalStorage = AsyncLocalStorage;
for (const test of ['proxy', 'lib/market/snapshots', 'lib/api/valuationChart', 'lib/market/exchange', 'lib/market/indicators', 'lib/stock/list', 'lib/stock/report/report', 'components/StockDetail/financials/format', 'components/StockDetail/financials/outline']) {
    const filename = fileURLToPath(new URL(`../src/${test}.test.ts`, import.meta.url));
    const source = ts.transpileModule(fs.readFileSync(filename, 'utf8'), {
        compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022, esModuleInterop: true },
    }).outputText;
    const context = { exports: {} };
    vm.runInNewContext(source, {
        module: context, exports: context.exports, require: createRequire(filename),
        process, console, URL, URLSearchParams, Headers, AbortController, AbortSignal,
    }, { filename });
}
