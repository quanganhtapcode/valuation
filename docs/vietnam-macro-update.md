# Vietnam economic data refresh

Installed daily at 08:00 (VPS timezone Asia/Ho_Chi_Minh), separately from the Yahoo currency/commodity job at 01:30 and FireAnt job at 07:00.

`automation/setup_cron.sh` retains this schedule on future installations. The fetcher is `scripts/fetch/vietnam_macro.py`. It fetches the 28 public TradingView `ECONOMICS:VN...` histories used by the Vietnam Macro UI, 10 more for Vietnam and others for the US, China and 12 other economies, 3 daily TradingView rates, and the Algolab, AriStock and FireAnt series in `scripts/fetch/macro_sources.py`. It upserts into `data/sqlite/macro_history.sqlite` without pruning existing history. It uses daily bars for the overnight interbank rate and monthly resolution for the other economic series, preserving the source observation dates for monthly, quarterly and annual indicators.

The job uses `automation/safe_run.sh` for backups, database locking, retries and row-count checks. Per-symbol retries handle temporary source disconnects. Exit 75 denotes a partial refresh: valid updates remain committed, failed symbols are reported and the wrapper retries. Unit-scale changes, histories without overlapping observation dates, and older source responses are rejected. Refresh metadata is stored separately in `macro_fetch_status`; observation dates are never replaced by fetch timestamps.

Logs: `logs/cron_vietnam_macro.log`. The first production refresh on 13 October 2026 completed 28/28 series and passed health checks. Examples: CPI/exports/imports September 2026, GDP Q3 2026, overnight interbank rate 9 October. Some source series remain older (e.g. deposit rate 2023 and M2 2024); these dates reflect the returned source history, not a failure to run the fetcher. Backend history responses can remain cached for up to one hour.

Checks:

```bash
bash -n automation/setup_cron.sh
.venv/bin/python scripts/fetch/vietnam_macro.py --symbols ECONOMICS:VNCPI --dry-run
```

A full run (no `--symbols`) also refreshes the sources in `scripts/fetch/macro_bulk.py`, which answer with many series at once:

- `ECB:USD...`: 21 currencies per US dollar, daily since 1999, from ECB reference rates through frankfurter.dev.
- `PINK:...`: 46 monthly commodity prices since 1960 from the World Bank Pink Sheet, asked for at most every 3 days. The file address changes each year, so it is read from the World Bank page.
- `WB:...`: 49 yearly World Bank indicators for Vietnam, asked for at most every 7 days.

`CROSS:...VND` rates are then computed from `FX_IDC:USDVND` (cleaner than Yahoo's `USDVND=X`, which jumps by over 2% on many days before 2012 and runs a day late) and the rate of each currency against the US dollar.

AriStock charts hold at most about 360 points, so daily series start around 2024 and grow with each run. Trade by partner country has no AriStock figures from 2023 to mid-2026; the statistics office fills them. Vietcombank's rate history (`/api/exchangerates`) is not used: the bank blocked this server after a bulk download on 1 January 2027.

A source that answers with data older than the saved rows is logged as "kept as it is" and does not count as a failure.

FireAnt is a separate data source, with 96 macro indicators across GDP (24), Prices (7), Business (10), Trade (12), Labour (10), Money (5), Consumer (5), Taxes (6), and InterestRate (17). Its macro endpoints exist but the current Macro frontend does not call them. The valuation service separately prioritizes FireAnt beta when suggesting WACC. Do not merge FireAnt macro values into TradingView histories without checking definitions, periods and units.

The 08:00 job copies 36 FireAnt indicators that no other source covers into `macro_prices` under `FIREANT:...` symbols, dated at the end of each period. FireAnt GDP levels by sector are left out: they mix price bases and cumulative figures. The TradingView quarterly GDP levels have the same problem (cumulative until Q1/2024, other price bases from 2021 and 2026), so the download names and note say so. TradingView's `VNGBV` budget balance is left out because its 2024 and 2025 values are not plausible.

`scripts/fetch/macro_history.py` refreshes the last three years of Yahoo currencies, commodities, US yields and stock indexes each day and keeps older rows. Load the whole history since 2000 once with `--range all` (about two minutes).

## Standard series

`macro_prices` keeps every source series under the source's own symbol; the Macro page reads it. The downloads use `macro_series(symbol, date, close, source)`, which holds one code per indicator, such as `VN_GDP_GROWTH`, `VN_CPI_YOY` or `USDVND`. `scripts/fetch/macro_standard.py` rebuilds it at the end of both macro jobs (about 2 seconds) from the list in `backend/services/macro_series.py`; names and units of the source symbols are in `backend/services/macro_names.py`.

- The first source of a code is the main one. Others only fill dates it lacks, and only if the median difference where they overlap is at most 3% of the usual size. A source that fails is logged and left out.
- Daily series use a second source only before the first and after the last date of the main one.
- Monthly, quarterly and yearly values are dated at the end of the period and appear once it is over. Yearly figures at the start of a monthly TradingView series are dropped. Interest rates above 60% are dropped as typing errors.
- Dong amounts are in VND billion and dollar amounts in USD million, except per-person figures and prices.
- Left out: the quarterly GDP levels (three price bases and cumulative values until Q1/2024), FireAnt's GDP in dollars (494 billion for 2025 against 514.7 at the World Bank) and GDP per person, TradingView's current account (disagrees with the balance of payments) and FireAnt's capital flows.
- `ECONOMICS:VNINBR` is the 3-month interbank rate (it equals Algolab's 3-month series), not the overnight one.

`backend/services/macro_detail.py` lists the detailed Vietnam series: trade by product and partner, GDP and industrial output by sector, CPI items and weights, visitors, transport, investment and budget lines. Their history comes from SSI Research's macro workbook of October 2024, kept as `SSI:...` symbols. Where AriStock has the same figure (trade, budget, FDI, retail) it is the main source and goes on after 2024; all such pages matched the workbook on the months both have. GDP and industrial output by sector, CPI items, visitors by country and transport go on from the workbook attached to each monthly report of the statistics office (`scripts/fetch/nso.py`, `NSO:...` symbols, reports since September 2023). Every two days the 08:00 job reads the reports of the last months again, because each one revises the month or quarter before. Quarterly reports also give investment by source of capital. Trade by partner comes from the yearly workbook `V03` on the office's import-export page (2021 on, an old `.xls` read with `xlrd`), which lags about a month behind AriStock; the office leads and AriStock adds the newest months. From June 2026 the office counts state credit for investment (`VN_INVEST_STATE_LOANS`) at about half the earlier level. The number of FDI projects adding capital is not published there, so `VN_FDI_PROJECTS_ADDED` ends in September 2024. IMF trade by partner was tried and not used: from September 2025 its Vietnam figures are estimates, up to 20% off. CPI weights are not in the reports: they are listed in `nso.py` for the baskets of 2019 and 2024, and a report with a new base year is left out with a warning until its weights are added. The 08:00 job asks for these AriStock pages every 4 days. Load the workbook again, or a newer one with the same layout, with:

```bash
.venv/bin/python scripts/fetch/ssi_history.py <workbook.xlsx>
```

Not taken from it: stock indexes, sector indexes and other Bloomberg columns, EU trade (SSI counts the UK in), and tables that stopped in 2018 or 2019.

Excel downloads of macro series are laid out by `backend/services/macro_workbook.py`: an overview with the change against last year, one table a frequency (periods across, days down) and charts. The look (blue information block, two-row header, bold groups with indented lines) is that of the financial statements and lives in `backend/services/workbook_style.py`. No download names its sources; `macro_series.source` stays in the database only.

To add an indicator, name its source symbol in `macro_names.py` and add a line to `macro_series.py`. A group holds at most 50 codes, the export limit.
