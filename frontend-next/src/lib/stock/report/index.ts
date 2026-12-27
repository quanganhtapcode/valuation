import { saveAs } from 'file-saver';
import type { Lang } from '@/lib/i18n/translations';
import type { ValuationResult } from '@/lib/types';
import type { ModelKey } from '@/lib/stock/valuationModels';
import { loadHistory, loadName } from './data';
import { buildReport } from './model';
import { reportText } from './text';

export type ReportFormat = 'excel' | 'pdf';

/** Builds the valuation on screen as an Excel model or a PDF report and saves it. */
export async function downloadReport(
    format: ReportFormat, symbol: string, lang: Lang, result: ValuationResult, weights: Partial<Record<ModelKey, number>>,
) {
    const [history, name] = await Promise.all([loadHistory(symbol), loadName(symbol, lang)]);
    const date = new Date();
    const report = buildReport({ symbol, name, lang, result, weights, history, date });
    const stamp = [date.getFullYear(), date.getMonth() + 1, date.getDate()].map(part => String(part).padStart(2, '0')).join('-');
    const filename = `${symbol}-${reportText[lang].file[format]}-${stamp}`;
    if (format === 'pdf') {
        const [{ buildPdf, loadFonts }, { loadExtras }] = await Promise.all([import('./pdf'), import('./extras')]);
        const [fonts, extras] = await Promise.all([loadFonts(lang), loadExtras(symbol, result)]);
        saveAs(buildPdf(report, extras, fonts).output('blob'), `${filename}.pdf`);
        return;
    }
    const { buildWorkbook } = await import('./excel');
    const buffer = await buildWorkbook(report).xlsx.writeBuffer();
    saveAs(new Blob([buffer], { type: 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet' }), `${filename}.xlsx`);
}
