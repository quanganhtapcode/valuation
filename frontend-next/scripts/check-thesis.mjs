// Checks the researched investment theses in reports/thesis, and without arguments also that the
// report fonts hold every character they need. Usage: node scripts/check-thesis.mjs [SYMBOL...]
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const assets = process.env.REPORT_ASSETS || path.resolve(root, '..', 'reports');
const folder = path.join(assets, 'thesis');
const symbols = process.argv.slice(2);
const files = symbols.length ? symbols.map(symbol => `${symbol}.json`) : fs.readdirSync(folder).filter(file => file.endsWith('.json'));
const limits = {
    points: { vi: [80, 380], en: [80, 380], cn: [32, 175] },
    risks: { vi: [80, 210], en: [80, 210], cn: [32, 100] },
};
// The report states facts without naming who published them; sources stay in the file.
const brokers = 'Vietcap|VCSC|SSI Research|HSC|MBS|MBS Research|KBSV|ACBS|VNDirect|VNDIRECT|BSC|VDSC|Rồng Việt|Mirae Asset|SHS|FPTS|Yuanta|TCBS|Maybank|Agriseco|BVSC|PSI|Vietstock|CafeF|FireAnt|Reuters|Bloomberg';
const cited = new RegExp(`((theo|according to|根据) (${brokers}))|((${brokers}) (dự báo|cho rằng|ước tính|kỳ vọng|nhận định|cho biết|giả định|expects?|forecasts?|estimates?|sees?|says?|assumes?))|((${brokers})(预计|认为|预测|称|估计|假设))`, 'i');
const day = /^\d{4}-\d{2}-\d{2}$/;
const validDay = value => typeof value === 'string' && day.test(value) && Number.isFinite(Date.parse(value))
    && new Date(value).toISOString().startsWith(value);
const populated = value => typeof value === 'string' && value.trim().length > 0;
const latin = new Set();
let failed = 0;

for (const file of files) {
    const problems = [];
    try {
        const thesis = JSON.parse(fs.readFileSync(path.join(folder, file), 'utf8'));
        if (`${thesis.symbol}.json` !== file) problems.push('symbol does not match the file name');
        if (!validDay(thesis.asOf)) problems.push('asOf must be YYYY-MM-DD');
        const seen = new Set();
        for (const [part, sizes] of Object.entries(limits)) {
            const entries = thesis[part] ?? [];
            if (entries.length !== 3) problems.push(`needs exactly 3 ${part}`);
            entries.forEach((entry, i) => {
                const name = `${part} ${i + 1}`;
                if (part === 'points' && !['revenue', 'margin', 'capital', 'roe', 'cashflow'].includes(entry.driver)) {
                    problems.push(`${name} has no valid valuation driver`);
                }
                for (const [lang, [titleMax, textMax]] of Object.entries(sizes)) {
                    const title = entry.title?.[lang] ?? '';
                    const text = entry.text?.[lang] ?? '';
                    if (!populated(title) || title.length > titleMax) problems.push(`${name} ${lang} title: ${title.length}/${titleMax}`);
                    if (!populated(text) || text.length > textMax) problems.push(`${name} ${lang} text: ${text.length}/${textMax}`);
                    const watch = entry.watch?.[lang] ?? '';
                    if (part === 'points' && (!populated(watch) || watch.length > (lang === 'cn' ? 75 : 150))) {
                        problems.push(`${name} ${lang} watch: ${watch.length} characters`);
                    }
                    for (const [field, value] of Object.entries({ title, text, watch })) {
                        if (!populated(value)) continue;
                        const key = [lang, field, value.trim().normalize('NFC')].join('|');
                        if (seen.has(key)) problems.push(`${name} repeats ${lang} ${field}`);
                        seen.add(key);
                        if ((lang === 'cn') !== /\p{Script=Han}/u.test(value)) problems.push(`${name} check language of ${lang} ${field}`);
                    }
                    const displayed = `${title} ${text} ${watch}`.normalize('NFC');
                    for (const ch of displayed) {
                        if (!/[\u3000-\u9fff\uff00-\uffef]/.test(ch)) latin.add(ch);
                    }
                    const source = displayed.match(cited) ?? (thesis.symbol !== 'VCI' && displayed.match(/viet\s*cap\b|\bVCSC\b/i));
                    if (source) problems.push(`${name} ${lang} names a source: "${source[0]}"`);
                }
                if (!Array.isArray(entry.sources) || !entry.sources.length || entry.sources.length > 3) problems.push(`${name} needs 1 to 3 sources`);
                const urls = new Set();
                for (const source of entry.sources ?? []) {
                    if (urls.has(source.url)) problems.push(`${name} repeats a source`);
                    urls.add(source.url);
                    if (source.date > thesis.asOf) problems.push(`${name} cites a source published after asOf`);
                    if (!populated(source.publisher) || !populated(source.title) || !URL.canParse(source.url) || !/^https?:\/\//.test(source.url ?? '')) problems.push(`${name} has an incomplete source`);
                    if (source.date !== undefined && !validDay(source.date)) problems.push(`${name} source date must be YYYY-MM-DD`);
                }
            });
        }
    } catch (error) { problems.push(error.message); }
    if (problems.length) { failed++; console.error(`${file}: ${problems.join('; ')}`); }
}
console.log(`${files.length - failed}/${files.length} theses valid`);

/** Code points in the font's Unicode BMP table (cmap format 4). */
function fontCharacters(file) {
    const data = fs.readFileSync(file);
    const found = new Set();
    for (let i = 0; i < data.readUInt16BE(4); i++) {
        const entry = 12 + i * 16;
        if (data.toString('latin1', entry, entry + 4) !== 'cmap') continue;
        const cmap = data.readUInt32BE(entry + 8);
        for (let j = 0; j < data.readUInt16BE(cmap + 2); j++) {
            const table = cmap + data.readUInt32BE(cmap + 4 + j * 8 + 4);
            if (data.readUInt16BE(table) !== 4) continue;
            const size = data.readUInt16BE(table + 6);
            for (let at = 0; at < size; at += 2) {
                const end = data.readUInt16BE(table + 14 + at);
                for (let code = data.readUInt16BE(table + 16 + size + at); code <= end && code < 0xffff; code++) found.add(code);
            }
        }
    }
    return found;
}

if (!symbols.length) {
    // The same sources as CHINESE_SOURCES in report-fonts.py.
    const sources = ['src/lib/stock/report/text.ts', 'src/lib/stock/sectors.ts', 'src/lib/i18n/translations.ts', ...files.map(file => path.join(folder, file))];
    const used = new Set(sources.map(file => fs.readFileSync(path.resolve(root, file), 'utf8')).join('').match(/[\u3000-\u9fff\uff00-\uffef]/g));
    for (const style of ['regular', 'bold']) {
        const latinFont = fontCharacters(path.join(assets, `fonts/report-${style}.ttf`));
        const missingLatin = [...latin].filter(char => !latinFont.has(char.codePointAt(0)));
        if (missingLatin.length) { failed++; console.error(`report-${style}.ttf lacks ${missingLatin.join('')}: check scripts/report-fonts.py`); }
        const has = fontCharacters(path.join(assets, `fonts/report-cn-${style}.ttf`));
        const missing = [...used].filter(char => !has.has(char.codePointAt(0)));
        if (missing.length) { failed++; console.error(`report-cn-${style}.ttf lacks ${missing.join('')}: run scripts/report-fonts.py`); }
    }
}
process.exitCode = failed ? 1 : 0;
