# Stock news review

The timer runs `scripts/ai_analysis.py --refresh-on-signals --no-notify-telegram`.
It only writes a local review queue in `data/cache/ai-news-review.json`. It does
not invoke an external model, send Telegram messages, or change published rows.
The queue is a snapshot of current signals, regenerated each run. Reviewers should
check company identity, dates and duplicate reports before preparing a new batch.
GPT-6.2 Sol analysis in the December 26 release was prepared in a reviewed session.
The server has no autonomous Sol connection.

## Evidence and financials

The model supplies summary and case citations by numeric ID. The application
resolves IDs against the input snapshot, retains HTTPS links where available,
and rejects malformed cases or missing references before saving. Review the
actual claims separately. Valid IDs alone cannot prove factual accuracy.

Financial statements come from the local quarterly dataset. Net revenue uses
isa3, profit after tax uses isa20 and operating cash flow uses cfa18. Values
are in billions of VND. Omit stale statements, unavailable revenue and growth
with missing or nonpositive prior values, losses or extreme base effects.
Financial comparisons describe past quarters and do not measure the impact of later news.

## Manual provider tests

`AI_NEWS_GROQ_MODELS` is an optional comma-separated stock-specific override.
Defaults are `openai/gpt-oss-120b,openai/gpt-oss-20b`. The existing provider order
and API key configuration apply. Manual generation can send article extracts and
quarterly metrics to the configured provider. For isolated tests use a copied
database via `VALUATION_CACHE_DB_PATH` and `--no-notify-telegram`. A targeted
run without a separate cache can replace a live result. Use `--dry-run` to
inspect candidate counts without provider calls.
