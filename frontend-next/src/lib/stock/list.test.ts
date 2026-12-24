import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { test } from 'node:test';
import vm from 'node:vm';
import ts from 'typescript';

const filename = path.join(process.cwd(), 'src/lib/stock/list.ts');
const sandbox = { exports: {} };
vm.runInNewContext(ts.transpileModule(fs.readFileSync(filename, 'utf8'), {
    compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022 },
}).outputText, { exports: sandbox.exports });
const { groupBySector, searchTickers, sectorPeers, shortName } = sandbox.exports as typeof import('./list');

const row = (symbol: string, sector: string) => ({ symbol, name: symbol, sector, exchange: 'HOSE' });
const symbols = (rows: { symbol: string }[]) => rows.map(ticker => ticker.symbol).join(',');
const tickers = [row('C', 'Bank'), row('A', 'Bank'), row('B', 'Bank'), row('X', 'Steel')];

test('peers wrap round the sector and leave out the stock itself', () => {
    assert.equal(symbols(sectorPeers(tickers, 'B')), 'C,A');
    assert.equal(symbols(sectorPeers(tickers, 'C', 1)), 'A');
    assert.equal(symbols(sectorPeers(tickers, 'X')), '');
    assert.equal(symbols(sectorPeers(tickers, 'NONE')), '');
});

test('sectors are ordered by size and keep every ticker', () => {
    const groups = groupBySector([...tickers, row('Y', '')], 'vi', 'Khác');
    assert.equal(groups.map(group => `${group.sector}:${symbols(group.items)}`).join(' '), 'Bank:A,B,C Khác:Y Steel:X');
});

test('short names drop the legal form but are never empty', () => {
    const short = (name: string, lang: 'vi' | 'en' = 'vi') => shortName({ ...row('T', ''), name, en_name: name }, lang);
    assert.equal(short('Ngân hàng Thương mại Cổ phần Á Châu'), 'Á Châu');
    assert.equal(short('Công ty Cổ phần Tập đoàn Hòa Phát'), 'Hòa Phát');
    assert.equal(short('Tổng Công ty Cổ phần Khoan'), 'Khoan');
    assert.equal(short('Tổng Công ty Sông Đà – CTCP'), 'Tổng Công ty Sông Đà');
    assert.equal(short('Công ty Cổ phần'), 'Công ty Cổ phần');
    assert.equal(short('An Binh Commercial Joint Stock Bank', 'en'), 'An Binh');
    assert.equal(short('Joint Stock Company', 'en'), 'Joint Stock Company');
});

test('search ignores accents and puts symbol matches first', () => {
    const list = [
        { ...row('AAA', ''), name: 'Công ty Cổ phần HPG Đông Á' },
        { ...row('HPG', ''), name: 'Công ty Cổ phần Tập đoàn Hòa Phát', en_name: 'Hoa Phat Group' },
        { ...row('HPGX', ''), name: 'Khác' },
    ];
    const search = (query: string) => symbols(searchTickers(list, query, 'vi'));
    assert.equal(search('hpg'), 'HPG,HPGX,AAA');
    assert.equal(search('hoa phat'), 'HPG');
    assert.equal(search(' Hòa  PHÁT '), 'HPG');
    assert.equal(search('dong a'), 'AAA');
    assert.equal(search('phat'), 'HPG');
    assert.equal(search('hat'), '');
    assert.equal(search('zzz'), '');
    assert.equal(search('  '), '');
});
