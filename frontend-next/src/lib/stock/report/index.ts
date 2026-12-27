import { saveAs } from 'file-saver';
import type { Lang } from '@/lib/i18n/translations';
import { refreshValuation } from './refresh';
import type { ModelKey } from '@/lib/stock/valuationModels';
import { loadHistory, loadName } from './data';
import { buildReport } from './model';
import { reportText } from './text';

export type ReportFormat = 'excel' | 'pdf';

/** Recalculates the valuation at download time and builds it as an Excel model or a PDF report and saves it. */
export async function downloadReport(
    format: ReportFormat, symbol: string, lang: Lang, inputs: Record<string, unknown>, customWeights?: Partial<Record<ModelKey, number>>,
) {
    const [history, name, result] = await Promise.all([
        loadHistory(symbol), loadName(symbol, lang), refreshValuation(symbol, inputs, customWeights),
    ]);
    const weights = customWeights ?? result.inputs?.model_weights as Partial<Record<ModelKey, number>>;
    if (!weights) throw new Error('Missing valuation weights');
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
