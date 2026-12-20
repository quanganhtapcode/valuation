import ExcelJS from 'exceljs';
import { apiFetch } from '@/lib/api/fetch';
import { saveAs } from 'file-saver';
import JSZip from 'jszip';
import { API_BASE } from '@/lib/api/core';
import { fetchHistoricalStatements, fetchLatestFinancialReportRow } from './data';
import { BS_ROWS, type CoordRegistry, IS_ROWS, PROJ_YEARS } from './layout';
import { createAssumptionsSheet } from './sheets/assumptions';
import { createComparablesSheet, createSectorPeersSheet } from './sheets/comparables';
import { buildDCFSheet } from './sheets/dcf';
import { createForecastDriversSheet, createModelAuditSheet } from './sheets/drivers';
import { createKeyRatiosSheet } from './sheets/ratios';
import { createCFSheet, createStatementsSheet } from './sheets/statements';
import { createSensitivitySheet } from './sheets/sensitivity';
import { createSummarySheet } from './sheets/summary';
import { styleWorkbook, toNumber } from './style';
import { createCoverSheet } from './sheets/cover';
import { consolidate } from './merge';

export class ReportGenerator {
    private toast: { show?: (msg: string, type: string) => void; hide?: () => void };

    constructor(toastManager?: { show?: (msg: string, type: string) => void; hide?: () => void }) {
        this.toast = toastManager ?? { show: (m, t) => console.log(`[${t}] ${m}`), hide: () => {} };
    }


    private showStatus(message: string, type: 'info' | 'error' | 'success' = 'info') {
        if (this.toast?.show) this.toast.show(message, type);
        else console.log(`[${type.toUpperCase()}] ${message}`);
    }


    // ── Public entry point ───────────────────────────────────────────────────
    async exportReport(
        stockData: Record<string, unknown>,
        valuationResults: Record<string, unknown>,
        assumptions: Record<string, unknown>,
        modelWeights: Record<string, unknown>,
        symbol: string
    ) {
        if (!stockData || !valuationResults) {
            this.showStatus('No data available to export report', 'error');
            return;
        }
        try {
            const wb = await this.createWorkbook(stockData, valuationResults, assumptions, modelWeights, symbol);
            const buf = await wb.xlsx.writeBuffer();
            const dateStr = new Date().toISOString().split('T')[0];

            // Try R2 raw statements
            let statementsArrayBuffer: ArrayBuffer | null = null;
            try {
                const resp = await apiFetch(
                    `${API_BASE}/stocks/${encodeURIComponent(symbol)}/report?proxy=1`,
                    { cache: 'no-store' }
                );
                if (resp.ok) statementsArrayBuffer = await resp.arrayBuffer();
            } catch { /* optional */ }

            if (statementsArrayBuffer) {
                const zip = new JSZip();
                zip.file(`${symbol}_Valuation_Model_${dateStr}.xlsx`, buf);
                zip.file(`${symbol}_Financial_Statements.xlsx`, statementsArrayBuffer);
                const blob = await zip.generateAsync({ type: 'blob' });
                saveAs(blob, `${symbol}_Valuation_Package_${dateStr}.zip`);
            } else {
                const blob = new Blob([buf], {
                    type: 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
                });
                saveAs(blob, `${symbol}_Valuation_Model_${dateStr}.xlsx`);
            }
            this.showStatus('Financial model downloaded!', 'success');

        } catch (err: unknown) {
            const msg = err instanceof Error ? err.message : String(err);
            console.error('ReportGenerator error:', err);
            this.showStatus('Error generating report: ' + msg, 'error');
        }
    }


    /** Build the same workbook used by browser downloads, without downloading it. */
    async createWorkbook(
        stockData: Record<string, unknown>, valuationResults: Record<string, unknown>,
        assumptions: Record<string, unknown>, modelWeights: Record<string, unknown>, symbol: string
    ): Promise<ExcelJS.Workbook> {
        this.showStatus('Fetching historical financial statements…', 'info');
        const [historical, cashflowRow] = await Promise.all([
            fetchHistoricalStatements(symbol),
            fetchLatestFinancialReportRow(symbol, 'cashflow'),
        ]);

        this.showStatus('Building financial model…', 'info');
        const dcf = (valuationResults.fcfe_details ?? valuationResults.fcff_details) as Record<string, unknown> | undefined;
        const policyWeights = (valuationResults.inputs as Record<string, unknown> | undefined)?.model_weights as Record<string, unknown> | undefined;
        const selectedWeights = Object.keys(modelWeights).length ? modelWeights : policyWeights;
        if (selectedWeights) {
            modelWeights = { fcfe: 0, fcff: 0, justified_pe: 0, justified_pb: 0, graham: 0, justified_ps: 0, ...selectedWeights };
        }
        const years = Math.max(1, Math.min(20, Math.trunc(toNumber(dcf?.years ?? assumptions.projectionYears, PROJ_YEARS))));

        const wb = new ExcelJS.Workbook();
        wb.creator = 'quanganh.org';
        wb.created = new Date();
        wb.calcProperties.fullCalcOnLoad = true;

        const noGrid = { views: [{ showGridLines: false }] };

        // Sheet order: Summary first (visible), then statements, then models
        const wsCover   = wb.addWorksheet('Cover',            noGrid);
        const wsSummary = wb.addWorksheet('Summary',          noGrid);
        const wsIS      = wb.addWorksheet('Income Statement', noGrid);
        const wsBS      = wb.addWorksheet('Balance Sheet',    noGrid);
        const wsCF      = wb.addWorksheet('Cash Flow',        noGrid);
        const wsRatios  = wb.addWorksheet('Key Ratios',       noGrid);
        const wsFCFE    = wb.addWorksheet('FCFE Model',       noGrid);
        const wsFCFF    = wb.addWorksheet('FCFF Model',       noGrid);
        const wsComp    = wb.addWorksheet('Comparables',      noGrid);
        const wsAssump  = wb.addWorksheet('Assumptions',      noGrid);
        const wsPeers   = wb.addWorksheet('Sector Peers',     noGrid);
        const wsDrivers = wb.addWorksheet('Forecast Drivers', noGrid);
        const wsAudit   = wb.addWorksheet('Model Audit',      noGrid);
        const wsSens    = wb.addWorksheet('Sensitivity',      noGrid);

        // Build financial statement sheets and collect coord registry
        const coordReg: CoordRegistry = {};
        createStatementsSheet(wsIS,  IS_ROWS,  historical.income,   historical.years, 'Income Statement',  symbol, coordReg);
        createStatementsSheet(wsBS,  BS_ROWS,  historical.balance,  historical.years, 'Balance Sheet',     symbol, coordReg);
        createCFSheet(wsCF, historical.cashflow, historical.years, symbol, coordReg);
        createKeyRatiosSheet(wsRatios, historical.years, coordReg, symbol);

        // Inputs / Assumptions sheet (yellow cells)
        createAssumptionsSheet(
            wsAssump, stockData, valuationResults, assumptions, modelWeights,
            symbol, cashflowRow, historical, years);

        // DCF sheets
        const fcfeRows = buildDCFSheet(wsFCFE, 'FCFE', valuationResults, years);
        const fcffRows = buildDCFSheet(wsFCFF, 'FCFF', valuationResults, years);

        // Comparables (combined P/E + P/B)
        createComparablesSheet(wsComp, valuationResults);

        // Summary first sheet
        createSummarySheet(wsSummary, stockData, valuationResults, modelWeights, symbol, years, { fcfe: fcfeRows, fcff: fcffRows });

        // Sector peers
        createSectorPeersSheet(wsPeers, valuationResults);
        createForecastDriversSheet(wsDrivers, historical, valuationResults, symbol, years);
        createModelAuditSheet(wsAudit, valuationResults, symbol);
        createSensitivitySheet(wsSens, valuationResults, symbol, years);

        // Sheet order is already set by worksheet creation order above

        createCoverSheet(wsCover, symbol, coordReg);
        // Four sheets like a banking model: Cover, Summary (outputs),
        // Assumptions (inputs) and one Model sheet with every schedule stacked.
        consolidate(wb, [
            ['Summary', ['Summary', 'Sensitivity']],
            ['Assumptions', ['Assumptions', 'Sector Peers', 'Model Audit']],
            ['Model', ['Income Statement', 'Balance Sheet', 'Cash Flow', 'Key Ratios', 'Forecast Drivers', 'FCFE Model', 'FCFF Model', 'Comparables'], `FINANCIAL MODEL — ${symbol}`],
        ]);
        styleWorkbook(wb);
        return wb;
    }

}
