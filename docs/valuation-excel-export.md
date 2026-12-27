# Valuation reports: Excel model and PDF

The Valuation tab offers two downloads, both built in the browser in the page's language (vi, en, cn). Each click requests a fresh VPS quote and recalculates the valuation with the last successful assumptions and current model selection. An explicitly entered price overrides the market quote. A missing price or failed recalculation stops the export. `lib/stock/report/index.ts` loads the
data, `model.ts` turns the valuation response into one `Report` object, and `excel.ts`
or `pdf.ts` draws it. Separate downloads may differ when the market moves.

## Excel model

Six sheets: Cover, Summary, Assumptions, DCF, Multiples, Financials. Blue cells are
inputs. Every result is a live formula, including the bear/base/bull cases and the two
5 × 5 sensitivity tables. The Cover sheet checks weights, price, growth below the
discount rate, the balance sheet, and that the model still matches the website; the last
check reads "edited" after an input changes. `calc.ts` works out the stored results so
previews and phones that do not recalculate show values. The projection length can only
be changed on the website.

## PDF report

An analyst report: recommendation, three investment theses, latest results, risks, news,
earnings forecast, valuation by model with ranges, assumptions, DCF bridge, sensitivity,
peers, price action, five-year financials and method.

| Part | Source |
| --- | --- |
| Three theses and three risks | `/stocks/SYMBOL/thesis` on the VPS, researched from broker reports and news |
| Fallback theses and risks | rules in `thesis.ts`, each tied to a number in the report |
| News summary, catalysts | `/stocks/SYMBOL/ai-analysis` and the valuation news overlay (Vietnamese) |
| Forecasts | VCI forecasts in the valuation response |
| Prices, signals | `/price-history`, `/technical` |

Any part can be missing; its section then shows a short note or is left out.

### Theses

Keep unfinished research in `docs/thesis-drafts/` at the repository root. The original
drafts remain there for comparison after revision. Only reviewed files belong in
the VPS publication directory. Each file needs the ticker as `symbol`, an ISO calendar
date as `asOf`, and two arrays of exactly three items each.

- `points` describes three distinct growth drivers, strongest first. Separate plans
  and forecasts from actual results. For each point set a `driver` from `revenue`,
  `margin`, `capital`, `roe` or `cashflow`. Include a `watch` object in all three languages
  identifying a measurable condition that weakens the thesis (150 characters for
  Vietnamese and English, 75 for Chinese).
- `risks` describes three downside triggers and their effects.

The first page follows the recommendation. Buy and hold reports lead with the three points
and list the risk titles; the risks section gives their full text. Sell reports lead with
the three risks under "Reasons for caution" and list the points as supporting factors.

Each item has a `title` and `text` in `vi`, `en` and `cn`, plus one to three `sources`
with publisher, title, URL and optional date. These references are public in JSON and
omitted from the PDF. Verify the figures and translations against the original sources
before publishing. From `frontend-next/`, run `node scripts/check-thesis.mjs SYMBOL`
for one ticker and `node scripts/check-thesis.mjs` for the full set including fonts.

The PDF falls back to model data for missing, incomplete, future-dated or expired
research. The review date is valid through day 180 in Vietnam time.

### Connecting theses to valuation

The PDF places company forecasts beside the operating conditions to monitor.
Revenue drivers use company sales growth, margin drivers use profit growth, and
capital and ROE drivers use company ROE. Cash flow uses the latest annual operating
cash flow and capex when both are available. These benchmarks are context for
assessing the operating evidence. They do not change the model inputs.

For active DCF models the report distinguishes the suggested growth rate from
the actual first-year rate after rounding or overrides. The sensitivity test lowers
first-year growth by one percentage point in all weighted DCF models, keeping
terminal growth, discount rates and model weights fixed. Separate P/E and P/B
tests reduce only the corresponding EPS or book value per share by 10% at a
fixed multiple. Tests are omitted when inputs fail to reproduce the original
component value within one dong per share. Each test starts from the same fair value.

### Fonts

jsPDF needs embedded fonts. The VPS `/report-fonts/<name>` endpoint holds a Manrope subset, and a Noto Sans SC
subset that loads only for Chinese and contains only the characters in use. After
changing Chinese text, use the publication command below if any glyph is missing.

## Publish on the VPS

Run from the repository root. The tracked `reports/` snapshot seeds a new installation
once with `python3 automation/publish_theses.py --init`. The live files are separate
under `data/stock-reports/current/`. Back up this directory and its release targets.
Copy the current JSON to a working directory, edit it, then publish only changed tickers.

```sh
python3 automation/publish_theses.py /path/to/FPT.json /path/to/VCB.json
```

The command locks concurrent publishers, copies the current release, validates all
languages and font coverage with Node, then switches a symlink atomically. Failed
validation leaves the previous release live. For new glyphs use the same command
with `--fonts /path/to/Manrope.ttf /path/to/NotoSansSC.ttf` and a Python interpreter
with fonttools. To restore one ticker, republish its JSON from a previous release.
The public GET routes load the current release on demand. No backend restart, Git push
or Vercel build is required for content changes. There is no public write endpoint.
