# SSI stock metric history backfill

Merged on 2026-10-13 into `data/sqlite/vci_stats_financial.sqlite`.

The SSI attachment was downloaded on 2026-10-11 from the SSI FinancialAnalysis/GetFinancialRatioV2 endpoint. It contains 48,508 quarterly observations (812 symbols) and 15,842 annual observations (894 symbols), starting in 2006. The original source is preserved at `data/financial-statements/ssi-stock-metrics/SSI_financial_ratios.sqlite` (SHA256 `2a28d650908f32aad10fdcaeb9d8fa6a39dd7df6115bbff2c6cf42ce7bfda3af`).

## Result

- Added 33,874 missing reporting periods and filled 291 missing metric cells in existing periods.
- Combined history: 83,499 periods, 1,553 symbols, 2006–2026.
- 881 symbols now have observations before 2018 (32,419 periods).
- Verified every previously populated Vietcap metric cell against the pre-merge backup: zero changed values and zero lost periods. SQLite quick_check returned `ok`.
- FPT, HPG, SSI, VCB and VNM each now start in 2006.

This is the union of available source history, not verified full IPO coverage. The source export starts in 2006 and lacks data for many symbols; some observations can precede listing. Missing periods and unmapped metrics remain missing; zero is preserved as a numeric value. The latest snapshot table is unchanged.

## Mapping and semantics

`ssi-stock-metrics-mapping.json` records all leading candidates and independently approved mappings for annual and quarterly data. Comparison joins on ticker, reporting year and quarter (5 means annual), excludes null/non-finite/near-zero observations, and evaluates relative error across the complete overlap. Standard mappings require at least 80% of values within 2%, median relative error at most 1.5%, and at least 20 symbols represented. Approved mappings cover 25 distinct target fields (22 annual, 16 quarterly). Annual PE/PB are explicitly approved source backfills, rather than exact-value-equivalent mappings.

Quarterly PE/PB/PS/EV-to-EBITDA are unique candidate matches on over 21,000 overlapping observations each: 62–64% within 2%, median relative error below 0.5%. They use a separately documented valuation threshold (60% within 2%, median error below 1%). Source prices and adjustment conventions differ, so these SSI values are used only for missing periods/cells. Annual valuation matches are much weaker. On 2026-10-13 the user explicitly approved importing missing annual PE/PB directly from SSI with a source note about differing valuation price conventions. Annual PS and EV/EBITDA remain unimported.

Period mappings are not interchangeable. SSI quarterly margins, asset turnover and days outstanding do not match the Vietcap historical definitions (consistent with quarter-only versus trailing-year calculations). Their annual versions match strongly and are imported only annually. Likewise quarterly quick ratio, deposit growth, CASA, CIR, ROIC and other unconfirmed fields are not substituted. Debt-to-equity and financial leverage both map to `ryq10` because the current Vietcap fields match that same source series; this preserves the existing platform definitions rather than claiming these are independently validated financial concepts.

## Storage and updates

- `stats_financial_history`: combined data used by existing APIs and downloads; populated Vietcap values take priority.
- `ssi_stats_financial_history`: normalized, period-specific SSI fallback values.
- `stock_metrics_provenance`: per-cell SSI attribution for inserted/backfilled values.
- `stock_metrics_imports`: source hash, original source metadata, exact mapping and import timestamp.
- `ticker-coverage.csv` and `merge-summary.json` under the preserved source directory document the resulting coverage.

The Vietcap fetcher clears SSI attribution for the periods it refreshes, writes Vietcap values, then restores SSI values only into null cells. Older SSI periods remain in place. Importing the same file again is idempotent. Import uses the existing `.safe-run.lock`, SQLite transactions, and a SQLite backup before writing. The backup from this import is `data/sqlite/vci_stats_financial.pre-ssi-metrics-20261013T150721555001Z.sqlite`.

```bash
python3 scripts/financials/merge_ssi_metrics.py \
  --ssi-db data/financial-statements/ssi-stock-metrics/SSI_financial_ratios.sqlite \
  --dry-run

# Apply with automatic pre-merge backup.
python3 scripts/financials/merge_ssi_metrics.py \
  --ssi-db data/financial-statements/ssi-stock-metrics/SSI_financial_ratios.sqlite

```

Validation: new merge/refresh regression passed; existing ingestion regression suite passed 37/38 tests. The unrelated cron installer assertion expects 17 rendered lines, whereas the current installer renders 18; no cron installer changes were made for this merge.

## Source notes in downloads

Downloads carry no source notes (removed 2027-01-01 on request): not on the page, in Excel files or in the CSV `README.md`. Only the column names `pe_ssi`, `pe_vietcap`, `pb_ssi` and `pb_vietcap` still tell the two P/E and P/B histories apart.

## Annual PE/PB extension

On 2026-10-13, added 6,629 missing annual PE/PB cells from SSI, preserving every previously populated metric cell. The yearly export uses these stored annual SSI values directly, not averages of quarterly values. The Downloads footer and CSV/Excel README notes explicitly disclose that source valuation price conventions may differ. Source-null values remain blank; this is not complete IPO coverage. A new pre-merge backup is `data/sqlite/vci_stats_financial.pre-ssi-metrics-20261013T154641828728Z.sqlite`.

## Source-specific PE/PB exports

Stock Metrics History CSV and Excel exports replace merged `pe`/`pb` with `pe_ssi`, `pe_vietcap`, `pb_ssi`, `pb_vietcap`. SSI values come directly from the normalized SSI history, including periods where Vietcap already has values. Vietcap values come from the shared history only when the cell has no SSI provenance. Missing source values remain blank; numeric zeroes are preserved. This applies to annual and quarterly exports. The latest Stock Metrics snapshot remains Vietcap `pe`/`pb`. No stored history values were changed for this export change.

## Bank-only export fields

NIM, CIR, CAR, CASA, NPL, LDR, loans growth and deposit growth are exported only for banks identified by the security catalog's boolean `isbank` flag (legacy bank-symbol fallback when classification is unavailable). Exports containing no banks omit these columns entirely. Mixed exports retain the columns for banks and leave nonbank cells blank, including misleading source zeroes. Applies to latest/history datasets and CSV/Excel.

## Simplified yearly exports

Annual-only Stock Metrics History exports contain `ticker`, `year_report` and metrics; `quarter_report` and `period_date` are omitted from both CSV and Excel. Quarterly and mixed exports retain those period fields. Excel no longer contains a README worksheet; source attribution is placed below the data in each metric worksheet. CSV ZIP packages retain README.md.

## Column names in downloads (2027-01-01)

- Statement and metric files start with `symbol`, `period` (`year`/`quarter`), `year`, `quarter`, `published_date`, like the market files. This replaces `ticker`, `period_kind`, `year_report`, `quarter_report`, `period_months` and `period_date`.
- Income statement, balance sheet and cash flow columns have readable names from `backend/services/financial_export/names.py` (`isa3` is `revenue`). Notes keep their codes. `variables.csv` in each CSV ZIP lists label, unit and former code.
- CSV and Stata metrics use percentage points and a `_pct` suffix (`roe` 0.26 is `roe_pct` 26). Ratios a bank does not have, and multiples of exactly 0, are blank. Excel metric sheets still hold fractions shown as percentages.
- Macro files call the number `value` and add its `unit`; `shape=wide` gives one column per series.
