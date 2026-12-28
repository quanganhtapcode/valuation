import { apiUrl } from '@/lib/api/config';
import { jsPDF } from 'jspdf';
import { locales } from '@/lib/i18n/localePath';
import { translations, type Lang } from '@/lib/i18n/translations';
import type { Extras } from './extras';
import { dcfValue, type Report } from './model';
import { ratiosOf, readStatements, topLine, type LineKey } from './statements';
import { fill, reportText, scenarioSummary, thesisText } from './text';
import { buildThesis, formatter, side, thesisReference, valuationBridge } from './thesis';

type Color = [number, number, number];
const INK: Color = [24, 32, 48];
const SOFT: Color = [100, 112, 130];
const RULE: Color = [218, 224, 233];
const NAVY: Color = [19, 46, 87];
const BLUE: Color = [50, 113, 210];
const PALE: Color = [196, 215, 243];
const GREEN: Color = [4, 120, 87];
const RED: Color = [190, 30, 50];
const AMBER: Color = [170, 95, 5];

const WIDTH = 595.28;
const HEIGHT = 841.89;
const EDGE = 42;
const INNER = WIDTH - EDGE * 2;
const BOTTOM = HEIGHT - 48;

export interface Fonts { regular: string; bold: string; hanRegular?: string; hanBold?: string }

async function fontFile(name: string): Promise<string> {
    const response = await fetch(apiUrl(`/report-fonts/${name}`), { cache: 'no-cache' });
    if (!response.ok) throw new Error(`Font ${name} failed to load (${response.status})`);
    const bytes = new Uint8Array(await response.arrayBuffer());
    let text = '';
    for (let i = 0; i < bytes.length; i += 0x8000) text += String.fromCharCode(...bytes.subarray(i, i + 0x8000));
    return btoa(text);
}

/** The Chinese files only load for Chinese reports. */
export async function loadFonts(lang: Lang): Promise<Fonts> {
    const names = lang === 'cn' ? ['report-regular', 'report-bold', 'report-cn-regular', 'report-cn-bold'] : ['report-regular', 'report-bold'];
    const [regular, bold, hanRegular, hanBold] = await Promise.all(names.map(fontFile));
    return { regular, bold, hanRegular, hanBold };
}

const HAN = /([\u3000-\u9fff\uff00-\uffef]+)/;

interface TextStyle { size?: number; bold?: boolean; color?: Color; align?: 'left' | 'right' | 'center'; link?: string }
interface Column { width: number; align?: 'left' | 'right' }
interface TableRow { cells: string[]; bold?: boolean; colors?: (Color | undefined)[]; fills?: (Color | undefined)[] }

/** A4 page with a cursor, wrapped text in two scripts, tables and plain shapes. */
class Paper {
    readonly doc = new jsPDF({ unit: 'pt', format: 'a4', compress: true });
    y = EDGE;

    constructor(fonts: Fonts, private readonly running: string) {
        const add = (data: string | undefined, name: string, style: string) => {
            if (!data) return;
            this.doc.addFileToVFS(`${name}-${style}.ttf`, data);
            this.doc.addFont(`${name}-${style}.ttf`, name, style);
        };
        add(fonts.regular, 'Latin', 'normal');
        add(fonts.bold, 'Latin', 'bold');
        add(fonts.hanRegular, 'Han', 'normal');
        add(fonts.hanBold, 'Han', 'bold');
    }

    private font(han: boolean, bold: boolean, size: number) {
        this.doc.setFont(han ? 'Han' : 'Latin', bold ? 'bold' : 'normal');
        this.doc.setFontSize(size);
    }

    private runs(text: string) { return text.split(HAN).filter(Boolean); }

    measure(text: string, size: number, bold = false): number {
        return this.runs(text).reduce((sum, run) => {
            this.font(HAN.test(run), bold, size);
            return sum + this.doc.getTextWidth(run);
        }, 0);
    }

    /** One line at a baseline. */
    write(text: string, x: number, y: number, { size = 9, bold = false, color = INK, align = 'left', link }: TextStyle = {}) {
        const clean = text.normalize('NFC');
        const width = align === 'left' && !link ? 0 : this.measure(clean, size, bold);
        let at = align === 'right' ? x - width : align === 'center' ? x - width / 2 : x;
        if (link) this.doc.link(at, y - size, width, size * 1.3, { url: link });
        this.doc.setTextColor(...color);
        for (const run of this.runs(clean)) {
            this.font(HAN.test(run), bold, size);
            this.doc.text(run, at, y);
            at += this.doc.getTextWidth(run);
        }
    }

    /** Breaks at spaces, and between Chinese characters except before closing punctuation. */
    wrap(text: string, width: number, size: number, bold = false): string[] {
        const parts = text.normalize('NFC').match(/[\u3000-\u9fff\uff00-\uffef][，。；：、）！？]*|\s+|[^\s\u3000-\u9fff\uff00-\uffef]+[，。；：、）！？]*/g) ?? [];
        const lines: string[] = [];
        let line = '';
        for (const part of parts) {
            if (line && this.measure((line + part).trimEnd(), size, bold) > width) {
                lines.push(line.trimEnd());
                line = part.trimStart();
            } else line += part;
        }
        if (line.trim()) lines.push(line.trimEnd());
        return lines;
    }

    /** Shortens a line that does not fit. */
    fit(text: string, width: number, size: number, bold = false): string {
        if (this.measure(text, size, bold) <= width) return text;
        let cut = text;
        while (cut && this.measure(`${cut}…`, size, bold) > width) cut = cut.slice(0, -1);
        return `${cut.trimEnd()}…`;
    }

    room(height: number) {
        if (this.y + height <= BOTTOM) return;
        this.newPage();
    }

    newPage() {
        this.doc.addPage();
        this.write(this.running, EDGE, 30, { size: 7.5, color: SOFT });
        this.line(EDGE, 37, WIDTH - EDGE);
        this.y = 56;
    }

    line(x1: number, y: number, x2: number, color: Color = RULE, width = 0.6) {
        this.doc.setDrawColor(...color).setLineWidth(width).line(x1, y, x2, y);
    }

    box(x: number, y: number, width: number, height: number, color: Color) {
        this.doc.setFillColor(...color).rect(x, y, width, height, 'F');
    }

    paragraph(text: string, { x = EDGE, width = INNER, size = 9, gap = 5, ...style }: TextStyle & { x?: number; width?: number; gap?: number } = {}) {
        const step = size * 1.5;
        for (const row of this.wrap(text, width, size, style.bold)) {
            this.room(step);
            this.write(row, x, this.y + size, { size, ...style });
            this.y += step;
        }
        this.y += gap;
    }

    bullets(items: string[], x = EDGE, width = INNER, color: Color = BLUE) {
        for (const item of items) {
            this.room(this.wrap(item, width - 11, 9).length * 13.5);
            this.doc.setFillColor(...color).circle(x + 2.2, this.y + 6, 1.5, 'F');
            this.paragraph(item, { x: x + 11, width: width - 11, gap: 3 });
        }
        this.y += 3;
    }

    /** `keep` is the height that must stay on the same page as the heading. */
    section(title: string, keep = 60) {
        this.y += 6;
        this.room(keep + 26);
        this.write(title, EDGE, this.y + 12, { size: 13, bold: true, color: NAVY });
        this.y += 19;
        this.line(EDGE, this.y, WIDTH - EDGE, NAVY, 0.9);
        this.y += 9;
    }

    subtitle(title: string, keep = 40) {
        this.room(keep + 16);
        this.write(title, EDGE, this.y + 9, { size: 9.5, bold: true });
        this.y += 16;
    }

    table(columns: Column[], head: string[] | null, rows: TableRow[], { x = EDGE, size = 8, height = 15 } = {}) {
        const total = columns.reduce((sum, column) => sum + column.width, 0);
        const draw = ({ cells, bold, colors, fills }: TableRow, heading = false) => {
            let left = x;
            cells.forEach((cell, i) => {
                const { width, align = i ? 'right' : 'left' } = columns[i];
                const background = fills?.[i];
                if (background) this.box(left, this.y, width, height, background);
                const strong = bold || heading;
                this.write(this.fit(cell, width - 6, size, strong), align === 'right' ? left + width - 3 : left + 3, this.y + height * 0.68,
                    { size, bold: strong, align, color: heading ? SOFT : colors?.[i] ?? INK });
                left += width;
            });
            this.y += height;
            this.line(x, this.y, x + total, heading ? SOFT : RULE, heading ? 0.8 : 0.4);
        };
        // Short tables stay whole.
        this.room(height * (rows.length > 12 ? 6 : rows.length + 1));
        if (head) draw({ cells: head }, true);
        for (const row of rows) {
            const page = this.doc.getNumberOfPages();
            this.room(height);
            if (head && this.doc.getNumberOfPages() !== page) draw({ cells: head }, true);
            draw(row);
        }
        this.y += 10;
    }

    finish(label: (page: number, count: number) => string, note: string) {
        const count = this.doc.getNumberOfPages();
        for (let page = 1; page <= count; page++) {
            this.doc.setPage(page);
            this.line(EDGE, HEIGHT - 36, WIDTH - EDGE);
            this.write(this.fit(note, INNER - 70, 6.8), EDGE, HEIGHT - 25, { size: 6.8, color: SOFT });
            this.write(label(page, count), WIDTH - EDGE, HEIGHT - 25, { size: 7.5, color: SOFT, align: 'right' });
        }
    }
}

const tone = (value: number): Color => (value >= 0 ? GREEN : RED);

/** Closing prices over a year, with the fair value as a dashed line when it fits the scale. */
function priceChart(paper: Paper, report: Report, extras: Extras, label: string, fairLabel: string, x: number, y: number, width: number, height: number) {
    const n = formatter(report.lang);
    const closes = extras.prices.map(row => row.close);
    paper.write(label, x, y + 8, { size: 8, bold: true });
    const top = y + 16;
    const [low, high] = [Math.min(...closes), Math.max(...closes)];
    const showFair = report.fair > low * 0.6 && report.fair < high * 1.4;
    const min = Math.min(low, showFair ? report.fair : low) * 0.98;
    const max = Math.max(high, showFair ? report.fair : high) * 1.02;
    const at = (value: number) => top + height - (value - min) / (max - min) * height;
    paper.line(x, top + height, x + width);
    paper.doc.setDrawColor(...BLUE).setLineWidth(1);
    const step = width / Math.max(1, closes.length - 1);
    paper.doc.lines(closes.slice(1).map((close, i) => [step, at(close) - at(closes[i])]), x, at(closes[0]));
    if (showFair) {
        paper.doc.setLineDashPattern([3, 2], 0);
        paper.line(x, at(report.fair), x + width, NAVY, 0.8);
        paper.doc.setLineDashPattern([], 0);
        const text = `${fairLabel} ${n.money(report.fair)}`;
        const base = at(report.fair) + (at(report.fair) < top + 12 ? 9 : -3);
        paper.box(x, base - 6.5, paper.measure(text, 7, true) + 3, 8.5, [255, 255, 255]);
        paper.write(text, x, base, { size: 7, bold: true, color: NAVY });
    }
    paper.write(n.day(extras.prices[0].date), x, top + height + 9, { size: 6.8, color: SOFT });
    paper.write(n.day(extras.prices[extras.prices.length - 1].date), x + width, top + height + 9, { size: 6.8, color: SOFT, align: 'right' });
}

/** Vertical bars from a zero line, one or two series per year, values on top. */
function barChart(paper: Paper, title: string, labels: string[], series: { name: string; values: (number | null)[]; colors: Color[] }[], format: (value: number) => string, x: number, width: number, height: number) {
    paper.write(paper.fit(title, width, 8, true), x, paper.y + 8, { size: 8, bold: true });
    const top = paper.y + (series.length > 1 ? 36 : 26);
    if (series.length > 1) {
        let left = x;
        for (const { name, colors } of series) {
            paper.box(left, paper.y + 14, 6, 6, colors[0]);
            paper.write(name, left + 9, paper.y + 20, { size: 7, color: SOFT });
            left += 20 + paper.measure(name, 7);
        }
    }
    const all = series.flatMap(({ values }) => values.map(value => value ?? 0));
    const max = Math.max(0, ...all);
    const min = Math.min(0, ...all);
    const scale = height / (max - min || 1);
    const zero = top + max * scale;
    const group = width / labels.length;
    const bar = Math.min(26, group * 0.72 / series.length);
    const floor = top + height + (min < 0 ? 9 : 0);
    labels.forEach((label, i) => {
        const center = x + group * (i + 0.5);
        series.forEach(({ values, colors }, s) => {
            const value = values[i];
            if (value === null) return;
            const left = center + (s - series.length / 2) * bar;
            const size = Math.max(0.5, Math.abs(value) * scale);
            paper.box(left + 1, value >= 0 ? zero - size : zero, bar - 2, size, colors[i] ?? colors[0]);
            paper.write(format(value), left + bar / 2, value >= 0 ? zero - size - 3 : zero + size + 7, { size: 6.2, color: SOFT, align: 'center' });
        });
        paper.write(label, center, floor + 12, { size: 7, color: SOFT, align: 'center' });
    });
    paper.line(x, zero, x + width);
    return floor + 20;
}

export function buildPdf(report: Report, extras: Extras, fonts: Fonts): jsPDF {
    const { lang, price, fair, upside, cases, history, kind } = report;
    const t = reportText[lang];
    const p = t.pdf;
    const n = formatter(lang);
    const names = translations[lang].detail.valuationTab;
    const verdict = report.verdict ? names[report.verdict] : '—';
    const verdictColor = !report.verdict ? SOFT : report.verdict === 'sell' ? RED : report.verdict === 'hold' ? AMBER : GREEN;
    const today = report.date.toLocaleDateString(locales[lang], { day: '2-digit', month: '2-digit', year: 'numeric' });
    const change = (value: number) => (Math.abs(value) < 0.005 ? p.flat : fill(value > 0 ? p.up : p.down, { pct: n.percent(Math.abs(value)) }));
    const paper = new Paper(fonts, `${report.symbol} · ${p.heading} · ${today}`);
    const { doc } = paper;
    doc.setProperties({ title: `${report.symbol} — ${p.heading}`, author: 'quanganh.org' });
    const { reasons, dangers } = buildThesis(report, extras);
    const statements = readStatements(kind, history);

    // ── First page: the call, why, and the key numbers ──
    paper.box(0, 0, WIDTH, 30, NAVY);
    paper.write('quanganh.org', EDGE, 19, { size: 9.5, bold: true, color: [255, 255, 255] });
    paper.write(`${p.heading} · ${today}`, WIDTH - EDGE, 19, { size: 8.5, color: [255, 255, 255], align: 'right' });
    paper.write(report.symbol, EDGE, 68, { size: 27, bold: true, color: NAVY });
    const after = EDGE + paper.measure(report.symbol, 27, true) + 12;
    paper.write(paper.fit(report.name, WIDTH - EDGE - after, 11, true), after, 56, { size: 11, bold: true });
    paper.write(report.industry, after, 69, { size: 8.5, color: SOFT });

    const facts: [string, string, Color][] = [
        [p.recommendation, verdict, verdictColor],
        [t.fair, fair > 0 ? n.money(fair) : '—', INK],
        [t.price, price > 0 ? n.money(price) : '—', INK],
        [t.upside, fair > 0 && price > 0 ? n.signed(upside) : '—', fair > 0 ? tone(upside) : SOFT],
    ];
    const cell = INNER / facts.length;
    paper.line(EDGE, 82, WIDTH - EDGE, NAVY, 0.9);
    facts.forEach(([label, value, color], i) => {
        paper.write(paper.fit(label, cell - 6, 7.5), EDGE + cell * i, 96, { size: 7.5, color: SOFT });
        paper.write(value, EDGE + cell * i, 114, { size: paper.measure(value, 15, true) > cell - 6 ? 11.5 : 15, bold: true, color });
    });
    paper.line(EDGE, 124, WIDTH - EDGE);
    paper.y = 134;

    const lead = fair > 0 && price > 0 ? [
        fill(p.lead[side(upside)], { fair: n.money(fair), pct: n.percent(Math.abs(upside)), price: n.money(price) }),
        !report.coverage.low && report.coverage.wide ? t.wideSpread : '',
    ].filter(Boolean).join(lang === 'cn' ? '' : ' ') : p.noFair;
    paper.paragraph(lead, { size: 10, bold: true, gap: 8 });

    const sideWidth = 176;
    const sideX = WIDTH - EDGE - sideWidth;
    const mainWidth = INNER - sideWidth - 22;
    const start = paper.y;
    let sideY = start;
    if (extras.prices.length > 20) {
        priceChart(paper, report, extras, p.priceChart, t.fair, sideX, sideY, sideWidth, 86);
        sideY += 128;
    }
    const closes = extras.prices.map(row => row.close);
    const forecast = extras.forecasts.filter(row => row.forecast);
    const nextEps = report.pe.ntm;
    const keyData: [string, string][] = [
        [`${t.marketCap} (${t.units.billion})`, n.money(report.marketCap / 1e9)],
        [p.trailingPe, report.eps > 0 ? n.times(price / report.eps) : '—'],
        [report.pe.estimated ? { vi: 'P/E NTM ước tính', en: 'Est. P/E NTM', cn: '预期 P/E NTM' }[lang] : 'P/E NTM', nextEps > 0 ? n.times(price / nextEps) : '—'],
        [p.priceBook, report.bvps > 0 ? n.exact(price / report.bvps) : '—'],
        [t.eps, n.money(report.eps)],
        [t.bvps, n.money(report.bvps)],
        ['ROE', report.eps && report.bvps > 0 ? n.percent(report.eps / report.bvps) : '—'],
    ];
    const dividend = forecast.find(row => row.year === report.date.getFullYear())?.dividendYield;
    if (dividend) keyData.push([p.dividend, n.percent(dividend)]);
    if (closes.length > 20) keyData.push(
        [p.yearRange, `${n.money(Math.max(...closes))} / ${n.money(Math.min(...closes))}`],
        [p.yearChange, n.signed(closes[closes.length - 1] / closes[0] - 1)],
    );
    paper.y = sideY;
    paper.write(p.keyData, sideX, paper.y + 8, { size: 9, bold: true });
    paper.y += 13;
    paper.table([{ width: 98 }, { width: sideWidth - 98 }], null, keyData.map(cells => ({ cells })), { x: sideX, size: 7.5, height: 14 });
    // Compare the model and market using one common, observable earnings or book-value base.
    if (price > 0 && cases.every(entry => entry.value > 0)) {
        const copy = scenarioSummary[lang];
        const useBook = kind !== 'general' || report.eps <= 0;
        const denominator = useBook ? report.bvps : report.eps;
        const multiple = (value: number) => denominator > 0 ? n.times(value / denominator) : '—';
        paper.write(copy.heading, sideX, paper.y + 9, { size: 9.5, bold: true, color: NAVY });
        paper.y += 14;
        paper.table([{ width: 51 }, { width: 43 }, { width: 39 }, { width: sideWidth - 133 }],
            ['', copy.value, useBook ? 'P/B' : 'P/E', copy.gap], [
                { cells: [copy.price, n.money(price), multiple(price), '—'] },
                ...cases.map(({ key, value, upside }): TableRow => ({
                    cells: [t.cases[key], n.money(value), multiple(value), n.signed(upside)],
                    colors: [undefined, undefined, undefined, tone(upside)],
                    bold: key === 'base', fills: key === 'base' ? [PALE, PALE, PALE, PALE] : undefined,
                })),
            ], { x: sideX, size: 7.2, height: 14 });
        if (denominator > 0) paper.paragraph(fill(copy.basis, { basis: useBook ? 'BVPS' : 'EPS' }),
            { x: sideX, width: sideWidth, size: 7, gap: 3, color: SOFT });
    }
    const sideEnd = paper.y;

    paper.y = start;
    // The case follows the call: what argues against the stock comes first when the report says sell.
    const { research } = extras;
    const cautious = report.verdict === 'sell' && !!(research || dangers.length);
    const heading = (text: string) => {
        paper.write(text, EDGE, paper.y + 10, { size: 12, bold: true, color: NAVY });
        paper.y += 20;
    };
    heading(cautious ? p.caution : p.thesis);
    if (research) {
        (cautious ? research.risks : research.points).forEach((point, i) => {
            const title = `${i + 1}. ${point.title[lang]}`;
            const text = point.text[lang];
            paper.room((paper.wrap(title, mainWidth, 9.5, true).length + paper.wrap(text, mainWidth, 9).length) * 14 + 14);
            paper.paragraph(title, { width: mainWidth, size: 9.5, bold: true, gap: 1 });
            paper.paragraph(text, { width: mainWidth, gap: 8 });
        });
        paper.paragraph(fill(p.researchNote, { date: n.day(research.asOf) }), { width: mainWidth, size: 7, color: SOFT, gap: 6 });
    } else paper.bullets(cautious ? dangers.slice(0, 3) : reasons, EDGE, mainWidth, cautious ? RED : undefined);
    if (extras.quarter) {
        const { period, revenue, revenueChange, profit, profitChange, operatingCash } = extras.quarter;
        const text = [
            revenue !== null && revenueChange !== null ? fill(p.quarterRevenue, { period, value: n.money(revenue), change: change(revenueChange) }) : '',
            profit !== null && profitChange !== null ? fill(p.quarterProfit, { period, value: n.money(profit), change: change(profitChange) }) : '',
            operatingCash !== null ? fill(p.quarterCash, { value: n.money(operatingCash) }) : '',
        ].filter(Boolean).join(lang === 'cn' ? '' : ' ');
        if (text) {
            paper.room(20 + paper.wrap(text, mainWidth, 9).length * 13.5);
            heading(p.quarter);
            paper.paragraph(text, { width: mainWidth, gap: 8 });
        }
    }
    const titles = (points: { title: Record<Lang, string> }[]) => points.map(point => point.title[lang]);
    const other = cautious ? (research ? titles(research.points) : reasons) : research ? titles(research.risks) : dangers.slice(0, 3);
    if (other.length) {
        paper.room(20 + paper.wrap(other[0], mainWidth - 11, 9).length * 13.5);
        heading(cautious ? p.support : p.risks);
        paper.bullets(other, EDGE, mainWidth, cautious ? GREEN : RED);
    }
    if (doc.getNumberOfPages() === 1) paper.y = Math.max(paper.y, sideEnd);

    const thesis = thesisText[lang];
    // ── Forecast ──
    paper.section(p.forecast, forecast.length ? 130 : 30);
    if (forecast.length) {
        const years = extras.forecasts;
        const heads = years.map(row => (row.forecast ? `${row.year}F` : String(row.year)));
        const show = (value: number | null, format: (v: number) => string) => (value === null ? '—' : format(value));
        const signedColors = (values: (number | null)[]) => [undefined, ...values.map(value => (value === null ? undefined : tone(value)))];
        const profitGrowth = years.map(row => row.profitGrowth);
        const revenueGrowth = years.map(row => row.revenueGrowth);
        const top = paper.y;
        const chartWidth = 170;
        const label = 112;
        const each = (INNER - chartWidth - 20 - label) / years.length;
        paper.table([{ width: label }, ...years.map(() => ({ width: each }))], ['', ...heads], [
            { cells: [p.epsRow, ...years.map(row => n.money(row.eps))], bold: true },
            { cells: [p.profitGrowth, ...profitGrowth.map(value => show(value, n.signed))], colors: signedColors(profitGrowth) },
            ...(revenueGrowth.some(value => value !== null) ? [{ cells: [p.revenueGrowth, ...revenueGrowth.map(value => show(value, n.signed))], colors: signedColors(revenueGrowth) }] : []),
            { cells: ['ROE', ...years.map(row => show(row.roe, n.percent))] },
            { cells: ['P/B', ...years.map(row => (row.bvps && row.bvps > 0 && price > 0 ? n.exact(price / row.bvps) : '—'))] },
            { cells: [p.peAtPrice, ...years.map(row => (row.eps > 0 && price > 0 ? n.times(price / row.eps) : '—'))] },
        ]);
        paper.paragraph(p.forecastNote, { size: 7.5, color: SOFT, width: INNER - chartWidth - 20 });
        const tableEnd = paper.y;
        paper.y = top;
        const chartEnd = barChart(paper, p.epsChart, heads, [{ name: '', values: years.map(row => row.eps), colors: years.map(row => (row.forecast ? PALE : BLUE)) }], n.money, WIDTH - EDGE - chartWidth, chartWidth, 62);
        paper.y = Math.max(tableEnd, chartEnd);
    } else paper.paragraph(p.noForecast);
    if (report.symbol === 'FPT') paper.paragraph(thesis.fpt, { size: 8.5, color: SOFT });

    if (research) {
        if (doc.getNumberOfPages() === 1) paper.newPage();
        paper.section(thesis.title);
        paper.paragraph(thesis.note, { size: 8.5, color: SOFT, gap: 10 });
        research.points.forEach((point, index) => {
            const name = `${index + 1}. ${point.title[lang]}`;
            const sign = point.watch[lang];
            // A bare condition needs a label, or it reads as a fact.
            const watch = /^(Theo dõi|Track|Watch|Monitor|跟踪|关注|监测|追踪|观察)/.test(sign) ? sign : fill(thesis.sign, { text: sign });
            const reference = thesisReference(point.driver, report, extras);
            const indent = 96;
            const width = INNER - indent;
            // Keep the driver label and its full explanation on the same page.
            const height = paper.wrap(name, width, 9.5, true).length * 14.25 + 3
                + (cautious ? paper.wrap(point.text[lang], width, 9).length * 13.5 + 3 : 0)
                + paper.wrap(watch, width, 9).length * 13.5 + 3
                + (reference ? paper.wrap(reference, width, 8).length * 12 + 4 : 0);
            paper.room(Math.max(height, paper.wrap(thesis.drivers[point.driver], indent - 8, 8.5, true).length * 12.75 + 5));
            const start = paper.y;
            paper.paragraph(thesis.drivers[point.driver], { width: indent - 8, size: 8.5, color: BLUE, bold: true });
            const labelEnd = paper.y;
            paper.y = start;
            paper.paragraph(name, { x: EDGE + indent, width, bold: true, size: 9.5, gap: 3 });
            if (cautious) paper.paragraph(point.text[lang], { x: EDGE + indent, width, gap: 3 });
            paper.paragraph(watch, { x: EDGE + indent, width, gap: 3 });
            if (reference) paper.paragraph(reference, { x: EDGE + indent, width, size: 8, color: SOFT, gap: 4 });
            paper.y = Math.max(labelEnd, paper.y);
            paper.line(EDGE, paper.y, WIDTH - EDGE);
            paper.y += 9;
        });
    }

    const bridge = valuationBridge(report);
    if (bridge.notes.length) {
        paper.section(thesis.model, 85);
        paper.bullets(bridge.notes);
    }
    if (bridge.stresses.length) {
        paper.subtitle(thesis.test, 48);
        paper.bullets(bridge.stresses, EDGE, INNER, AMBER);
    }

    // ── Valuation ──
    const used = report.lines.filter(line => line.value > 0);
    paper.section(p.valuation, 150);
    if (used.length) {
        paper.table([{ width: 175 }, { width: 85 }, { width: 110 }, { width: 70 }, { width: INNER - 440 }],
            [t.model, `${t.value} (${t.units.vnd})`, t.upside, t.weight, t.contribution],
            [
                ...report.lines.map(line => ({
                    cells: [t.models[line.key], line.value > 0 ? n.money(line.value) : '—', line.value > 0 && price > 0 ? n.signed(line.value / price - 1) : '—',
                        line.share > 0 ? n.percent(line.share) : line.value > 0 ? '0%' : line.applicable ? t.noValue : t.notApplicable, line.share > 0 ? n.money(line.share * line.value) : '—'],
                    colors: [line.share > 0 ? INK : SOFT, undefined, line.value > 0 ? tone(line.value - price) : SOFT, undefined, undefined],
                })),
                ...(fair > 0 ? [{ cells: [t.fair, n.money(fair), n.signed(upside), n.percent(1), n.money(fair)], bold: true, colors: [undefined, undefined, tone(upside)] }] : []),
            ]);

        // Range of each model from the bear to the bull case.
        const rows = [
            ...used.map(line => ({ label: t.models[line.key], values: cases.map(entry => Number(entry.values[line.key]) || 0), strong: false })),
            ...(fair > 0 ? [{ label: t.fair, values: cases.map(entry => entry.value), strong: true }] : []),
        ];
        const height = rows.length * 19 + 34;
        paper.subtitle(p.range, height);
        const low = Math.min(price, ...rows.map(row => row.values[0]));
        const high = Math.max(price, ...rows.map(row => row.values[2]));
        const pad = (high - low || high) * 0.06;
        const left = EDGE + 172;
        const span = WIDTH - EDGE - 40 - left;
        const at = (value: number) => left + 34 + (value - low + pad) / (high - low + pad * 2 || 1) * (span - 34);
        const label = (value: number, x: number, y: number, align: 'left' | 'right') => {
            const text = n.money(value);
            const size = paper.measure(text, 6.8);
            paper.box(align === 'right' ? x - size - 1 : x - 1, y - 7, size + 2, 9, [255, 255, 255]);
            paper.write(text, x, y, { size: 6.8, color: SOFT, align });
        };
        if (price > 0) {
            doc.setLineDashPattern([2.5, 2], 0).setDrawColor(...RED).setLineWidth(0.8).line(at(price), paper.y - 1, at(price), paper.y + rows.length * 19);
            doc.setLineDashPattern([], 0);
        }
        for (const { label: name, values, strong } of rows) {
            const [from, base, to] = values.map(at);
            paper.write(paper.fit(name, 168, 8, strong), EDGE, paper.y + 11, { size: 8, bold: strong });
            paper.box(from, paper.y + 4, Math.max(2, to - from), 9, strong ? BLUE : PALE);
            paper.box(base - 1, paper.y + 2, 2, 13, NAVY);
            label(values[0], from - 4, paper.y + 11, 'right');
            label(values[2], Math.max(to, from + 2) + 4, paper.y + 11, 'left');
            paper.y += 19;
        }
        if (price > 0) {
            paper.write(`${t.price} ${n.money(price)}`, at(price), paper.y + 8, { size: 7, bold: true, color: RED, align: 'center' });
        }
        paper.y += 13;
        paper.paragraph(p.rangeNote, { size: 7.5, color: SOFT, gap: 8 });

        paper.subtitle(p.assumptions, 120);
        const thirds = [{ width: 190 }, ...cases.map(() => ({ width: (INNER - 190) / 3 }))];
        const row = (label: string, pick: (entry: typeof cases[number]) => string, bold = false): TableRow => ({ cells: [label, ...cases.map(pick)], bold });
        paper.table(thirds, ['', ...cases.map(entry => t.cases[entry.key])], [
            row(t.growthFirst.replace(/ ?\(.*\)/, ''), entry => n.percent(entry.growth)),
            row(t.growthTerminal.replace(/ ?\(.*\)/, ''), entry => n.percent(entry.terminal)),
            row(t.ke, entry => n.percent(entry.ke)),
            ...(report.dcf.fcff.applicable ? [row(t.wacc, entry => n.percent(entry.wacc))] : []),
            row(`P/E · ${t.caseMultiple}`, entry => n.exact(entry.peFactor)),
            row(`P/B · ${t.caseMultiple}`, entry => n.exact(entry.pbFactor)),
            row(`${t.fair} (${t.units.vnd})`, entry => (entry.value > 0 ? n.money(entry.value) : '—'), true),
            row(t.upside, entry => (entry.value > 0 ? n.signed(entry.upside) : '—')),
        ]);
    }

    const shown = report.dcf.fcff.usable ? 'fcff' as const : report.dcf.fcfe.usable ? 'fcfe' as const : null;
    if (!shown) paper.paragraph(report.dcf.fcff.applicable ? p.noDcfReason.noData : p.noDcfReason.notApplicable, { color: SOFT });
    else {
        const both = (['fcfe', 'fcff'] as const).filter(key => report.dcf[key].usable);
        const parts = report.position.perShare;
        const value = (label: string, pick: (key: 'fcfe' | 'fcff') => string, bold = false): TableRow => ({ cells: [label, ...both.map(pick)], bold });
        paper.subtitle(`${p.dcfTable} (${t.units.vnd})`, 135);
        paper.table([{ width: 260 }, ...both.map(() => ({ width: (INNER - 260) / both.length }))], ['', ...both.map(key => key.toUpperCase())], [
            value(t.baseFlow, key => n.money(report.dcf[key].input.base)),
            value(t.sumPresent, key => n.money(report.dcf[key].pvFlows)),
            value(t.terminalPresent, key => n.money(report.dcf[key].pvTerminal)),
            value(t.plusCash, () => n.money(parts.cash)),
            value(t.plusInvestments, () => n.money(parts.investments)),
            value(t.lessMinority, () => n.money(-parts.minority)),
            value(t.lessDebt, key => (key === 'fcff' ? n.money(-parts.debt) : '—')),
            value(t.equityValue, key => n.money(report.dcf[key].equity), true),
        ]);
        const { input } = report.dcf[shown];
        const steps = [-0.02, -0.01, 0, 0.01, 0.02];
        paper.subtitle(`${t.sensitivity}: ${t.sensitivityGrowth} (${shown.toUpperCase()}, ${t.units.perShare})`, 90);
        paper.table([{ width: 111 }, ...steps.map(() => ({ width: (INNER - 111) / 5 }))],
            [`${shown === 'fcff' ? 'WACC' : 'Ke'} \\ ${t.growth}`, ...steps.map(step => n.percent(input.growth + step))],
            steps.map((rateStep, i) => {
                const values = steps.map(step => dcfValue({ ...input, growth: input.growth + step, rate: input.rate + rateStep }));
                return {
                    cells: [n.percent(input.rate + rateStep), ...values.map(n.money)],
                    colors: [undefined, ...values.map(entry => tone(entry - price))],
                    fills: [undefined, ...values.map((_, j) => (i === 2 && j === 2 ? [226, 236, 250] as Color : undefined))],
                };
            }));
    }

    if (report.peers.length) {
        const peers = report.peers.slice(0, 8);
        paper.subtitle(`${t.peers}: ${report.industry}`, 165);
        const widths = [{ width: 111 }, ...[0, 1, 2, 3].map(() => ({ width: (INNER - 111) / 4 }))];
        const positive = (value: number, format: (v: number) => string) => (value > 0 ? format(value) : '—');
        paper.table(widths, [t.symbol, `${t.marketCap} (${t.units.billion})`, 'P/E', 'P/B', 'ROE'], [
            { cells: [report.symbol, n.money(report.marketCap / 1e9), positive(price / report.eps, n.times), positive(price / report.bvps, n.exact), report.bvps > 0 ? n.percent(report.eps / report.bvps) : '—'], bold: true },
            ...peers.map(peer => ({ cells: [peer.symbol, n.money(peer.marketCap / 1e9), positive(peer.pe, n.times), positive(peer.pb, n.exact), peer.roe ? n.percent(peer.roe) : '—'] })),
            { cells: [t.peerMedian, '', positive(report.pe.peer, n.times), positive(report.pb.peer, n.exact), ''], bold: true },
        ]);
    }

    // ── News ──
    paper.section(p.news, extras.summary || extras.news.length ? 80 : 30);
    if (lang !== 'vi' && (extras.summary || extras.news.length)) paper.paragraph(p.newsLanguage, { size: 7.5, color: SOFT, gap: 4 });
    if (extras.summary) paper.paragraph(extras.summary, { gap: 7 });
    if (extras.catalysts.length) { paper.subtitle(p.catalysts); paper.bullets(extras.catalysts, EDGE, INNER, GREEN); }
    if (extras.watch) { paper.subtitle(p.watch); paper.paragraph(extras.watch, { gap: 8 }); }
    if (extras.news.length) {
        paper.subtitle(p.recent);
        for (const item of extras.news.slice(0, 6)) {
            paper.room(14);
            paper.write(n.day(item.date), EDGE, paper.y + 8, { size: 7.5, color: SOFT });
            paper.write(paper.fit(item.title, INNER - 150, 8), EDGE + 56, paper.y + 8, { size: 8, color: item.url ? BLUE : INK, link: item.url || undefined });
            paper.write(paper.fit(item.source, 86, 7.5), WIDTH - EDGE, paper.y + 8, { size: 7.5, color: SOFT, align: 'right' });
            paper.y += 14;
        }
        paper.y += 6;
    } else if (!extras.summary) paper.paragraph(p.noNews);

    // ── Risks and price action ──
    // The first page already gives the researched risks in full when it leads with them.
    const risks = cautious ? [] : research?.risks ?? [];
    if (risks.length || dangers.length || extras.concerns.length) {
        paper.section(p.risks, risks.length ? 190 : 60);
        for (const risk of risks) {
            const title = risk.title[lang];
            const text = risk.text[lang];
            paper.room(paper.wrap(title, INNER, 9.5, true).length * 14.25 + 1 + paper.wrap(text, INNER, 9).length * 13.5);
            paper.paragraph(title, { size: 9.5, bold: true, color: RED, gap: 1 });
            paper.paragraph(text, { gap: 8 });
        }
        const otherRisks = [...dangers, ...extras.concerns];
        if (otherRisks.length) paper.bullets(otherRisks, EDGE, INNER, RED);
    }
    if (extras.technical) {
        const { rsi, average200, support, resistance, buy, sell, date } = extras.technical;
        paper.section(p.technical, 40);
        const gap = average200 ? price / average200 - 1 : 0;
        paper.paragraph([
            fill(p.technicalLine, { date: n.day(date), buy, sell }),
            rsi !== null ? fill(p.rsi, { value: n.times(rsi) }) : '',
            average200 ? fill(p.average[side(gap)], { pct: n.percent(Math.abs(gap)), value: n.money(average200) }) : '',
            support && resistance ? fill(p.levels, { support: n.money(support), resistance: n.money(resistance) }) : '',
        ].filter(Boolean).join(lang === 'cn' ? '' : ' '));
    }

    // ── Financials ──
    const count = history.years.length;
    if (count) {
        paper.section(p.financials, 335);
        const main = topLine(kind);
        const billions = (line: LineKey) => statements.line(line).map(value => (value === null ? null : value / 1e9));
        paper.y = barChart(paper, fill(p.profitChart, { line: t.lines[main] }), history.years.map(String), [
            { name: t.lines[main], values: billions(main), colors: [PALE] }, { name: t.lines.parentProfit, values: billions('parentProfit'), colors: [BLUE] },
        ], n.money, EDGE, INNER, 90) + 6;
        const shownLines: LineKey[] = kind === 'bank'
            ? ['netInterest', 'operatingIncome', 'preProvision', 'provision', 'parentProfit', 'loans', 'deposits', 'assets', 'equity']
            : kind === 'insurance' ? ['insuranceRevenue', 'pretax', 'parentProfit', 'assets', 'liabilities', 'equity']
                : ['revenue', 'grossProfit', 'operatingProfit', 'parentProfit', 'operatingCash', 'capex', 'assets', 'liabilities', 'equity'];
        const columns = [{ width: 171 }, ...history.years.map(() => ({ width: (INNER - 171) / count }))];
        paper.table(columns, [t.units.billion, ...history.years.map(String)], shownLines.map(line => ({
            cells: [t.lines[line], ...billions(line).map(value => (value === null ? '—' : n.money(value)))], bold: line === main || line === 'parentProfit',
        })));
        paper.table(columns, [t.ratioTitle, ...history.years.map(String)], ratiosOf(kind).map(({ label, format }) => ({
            cells: [t.ratios[label], ...statements.ratio(label).map(value => (value === null ? '—' : format === 'percent' ? n.percent(value) : n.exact(value)))],
        })));
    }

    const methodHeight = p.methodLines.reduce((height, line) => height + paper.wrap(line, INNER - 11, 9).length * 13.5 + 3, 42);
    paper.section(p.method, methodHeight);
    paper.bullets([...p.methodLines], EDGE, INNER, SOFT);
    paper.paragraph(`${t.source} ${t.disclaimer}`, { size: 7.5, color: SOFT });
    paper.finish((page, pages) => fill(p.page, { page, count: pages }), t.disclaimer);
    return doc;
}
