#!/bin/bash
# Installs crontab for VPS. Safe to re-run (strips old entries first).
# Piped through tr -d '\r' to strip Windows CRLF if script was edited on Windows.

set -euo pipefail

DRY_RUN=0
case "${1:-}" in
  --dry-run) DRY_RUN=1 ;;
  "") ;;
  *) echo "Usage: $0 [--dry-run]" >&2; exit 2 ;;
esac

# Remote uploads are opt-in; high-frequency jobs should not transfer a full
# SQLite backup every few minutes. Keep the deployed VPS CPU/schedule budget.
RCLONE="--keep-remote 30"
if [[ -n "${VCI_BACKUP_REMOTE:-}" ]]; then
  printf -v remote_arg '%q' "$VCI_BACKUP_REMOTE"
  RCLONE="$RCLONE --rclone-remote $remote_arg"
fi

# ── High-frequency jobs ───────────────────────────────────────────────────────

CRON_SCREENER="*/30 9-15 * * 1-5 cd /var/www/valuation && bash automation/safe_run.sh --name screener --db data/sqlite/vci_screening.sqlite --retries 2 --retry-sleep 12 --drop-total-pct 0.20 --keep-ratio 0.60 $RCLONE --command \".venv/bin/python scripts/fetch/vci_screener.py --start-page 0 --page-size 50 --no-filter --db data/sqlite/vci_screening.sqlite --workers 1 --sleep 1 --retries 4 --backoff 1.2 && .venv/bin/python scripts/fetch/vci_screener.py --start-page 0 --page-size 50 --db data/sqlite/vci_screening.sqlite --workers 1 --sleep 1 --retries 4 --backoff 1.2\" >> logs/cron_screener.log 2>&1"

CRON_FOREIGN="*/30 9-15 * * 1-5 cd /var/www/valuation && bash automation/safe_run.sh --name foreign --db data/sqlite/vci_foreign.sqlite --retries 2 --retry-sleep 12 --drop-total-pct 0.40 --keep-ratio 0.60 $RCLONE --command \".venv/bin/python scripts/fetch/vci_foreign.py --db data/sqlite/vci_foreign.sqlite\" >> logs/cron_foreign.log 2>&1"

CRON_NEWS="5 * * * * cd /var/www/valuation && bash automation/safe_run.sh --name market_news --db data/sqlite/vci_market_news.sqlite --retries 1 --retry-sleep 20 --drop-total-pct 0.30 --keep-ratio 0.70 $RCLONE --command \".venv/bin/python scripts/fetch/vci_market_news.py --db data/sqlite/vci_market_news.sqlite --pages 5 --page-size 50 --days-back 30 --prune-days 90 --workers 1 --retries 3 --backoff 1.3\" >> logs/cron_vci_market_news.log 2>&1"
CRON_NEWS_INTRADAY="15,25,35,45,55 9-15 * * * cd ${CRON_NEWS#* cd }"
CRON_STANDARD="12,42 * * * * cd /var/www/valuation && mkdir -p data/standard && flock -n data/standard/refresh.lock .venv/bin/python -m scripts.sync_standard_data >> logs/cron_standard.log 2>&1"

# ── End-of-day jobs ───────────────────────────────────────────────────────────────

CRON_STATS_FINANCIAL="5 16 * * 1-5 cd /var/www/valuation && bash automation/safe_run.sh --name stats_financial --db data/sqlite/vci_stats_financial.sqlite --retries 2 --retry-sleep 15 --drop-total-pct 0.15 --keep-ratio 0.80 $RCLONE --command \".venv/bin/python scripts/fetch/vci_stats_financial.py --incremental --db data/sqlite/vci_stats_financial.sqlite --workers 1 --delay 1 --retries 2\" >> logs/cron_stats_financial.log 2>&1"

# After the close and the statistics job; only the daily timeframe is stored.
CRON_TECHNICAL="45 16 * * 1-5 cd /var/www/valuation && bash automation/safe_run.sh --name technical --db data/sqlite/vci_technical.sqlite --retries 2 --retry-sleep 20 --drop-total-pct 0.20 --keep-ratio 0.80 $RCLONE --command \".venv/bin/python scripts/fetch/vci_technical.py --db data/sqlite/vci_technical.sqlite\" >> logs/cron_technical.log 2>&1"

# ── Daily jobs ────────────────────────────────────────────────────────────────

# The source publishes each session at about 06:12 the next morning, so these run Tue-Sat.
CRON_PRICE_HISTORY="25 6 * * 2-6 cd /var/www/valuation && bash automation/safe_run.sh --name price_history --db data/sqlite/vci_price_history.sqlite --retries 2 --retry-sleep 20 --drop-total-pct 0.05 --keep-ratio 0.90 $RCLONE --command \".venv/bin/python -m backend.updater.price_history\" >> logs/price_history_update.log 2>&1"

# Saturday, for downloads only. Fetchable again at any time, so its backups stay on this server.
CRON_ADJUSTED_PRICES="50 6 * * 6 cd /var/www/valuation && bash automation/safe_run.sh --name adjusted_prices --db data/sqlite/vci_adjusted_prices.sqlite --retries 2 --retry-sleep 20 --drop-total-pct 0.05 --keep-ratio 0.90 --command \".venv/bin/python -m backend.updater.adjusted_prices\" >> logs/adjusted_prices.log 2>&1"

CRON_RATIO_DAILY="35 6 * * 2-6 cd /var/www/valuation && bash automation/safe_run.sh --name ratio_daily --db data/sqlite/vci_ratio_daily.sqlite --retries 2 --retry-sleep 15 --drop-total-pct 0.20 --keep-ratio 0.70 $RCLONE --command \".venv/bin/python scripts/fetch/vci_ratio_daily.py --db data/sqlite/vci_ratio_daily.sqlite --workers 1 --delay 1 --retries 2\" >> logs/cron_ratio_daily.log 2>&1"

CRON_SHAREHOLDERS="10 13 * * 0 cd /var/www/valuation && bash automation/safe_run.sh --name shareholders --db data/sqlite/vci_shareholders.sqlite --retries 2 --retry-sleep 20 --drop-total-pct 0.30 --keep-ratio 0.70 $RCLONE --command \".venv/bin/python scripts/fetch/vci_shareholders.py --db data/sqlite/vci_shareholders.sqlite --workers 1 --delay 1 --retries 2\" >> logs/cron_shareholders.log 2>&1"

CRON_INDEX_HISTORY="20 6 * * 2-6 cd /var/www/valuation && bash automation/safe_run.sh --name index_history --db data/sqlite/vci_index_history.sqlite --retries 2 --retry-sleep 15 --drop-total-pct 0.05 --keep-ratio 0.90 $RCLONE --command \".venv/bin/python scripts/fetch/vci_index_history.py --incremental --indexes VNINDEX,HNXIndex,HNXUpcomIndex,VN30 --start-page 0 --end-page 45 --size 50 --db data/sqlite/vci_index_history.sqlite --retries 3 --backoff 0.8\" >> logs/cron_index_history.log 2>&1"

CRON_VALUATION="30 18 * * * cd /var/www/valuation && bash automation/safe_run.sh --name valuation --db data/sqlite/vci_valuation.sqlite --retries 2 --retry-sleep 20 --drop-total-pct 0.30 --keep-ratio 0.70 $RCLONE --command \".venv/bin/python scripts/fetch/vci_valuation.py --db data/sqlite/vci_valuation.sqlite\" >> logs/cron_valuation.log 2>&1"

# Again after the morning publication, for market breadth.
CRON_VALUATION_MORNING="${CRON_VALUATION/30 18 \* \* \* /50 6 * * 2-6 }"

CRON_FINANCIALS="15 18 * * 0 cd /var/www/valuation && bash automation/safe_run.sh --name financials --check-pending --db data/sqlite/vci_financials.sqlite --retries 2 --retry-sleep 20 --drop-total-pct 0.30 --keep-ratio 0.70 $RCLONE --command \".venv/bin/python scripts/fetch/vci_financials.py --db-path data/sqlite/vci_financials.sqlite --workers 3 --delay 0.12 --batch-size 40 --max-years 0 --max-quarters 0 --resume-missing --resume-since-hours 144\" >> logs/cron_financials.log 2>&1"

# Continue incomplete weekly financial refreshes on subsequent nights.
CRON_FINANCIALS_CATCHUP="${CRON_FINANCIALS/15 18 \* \* 0 /15 1 * * 1-6 }"

CRON_NEWS_EVENTS="37 * * * * cd /var/www/valuation && bash automation/safe_run.sh --name news_events --db data/sqlite/vci_news_events.sqlite --retries 0 --drop-total-pct 0.10 --keep-ratio 0.90 $RCLONE --command \".venv/bin/python -m backend.updater.news --incremental --workers 1 --interval 4 --batch-size 360 --refresh-hours 23 --retries 1 --max-consecutive-errors 4 --max-runtime 2400\" >> logs/cron_news_events.log 2>&1"

CRON_FIREANT_MACRO="0 7 * * * cd /var/www/valuation && bash automation/safe_run.sh --name fireant_macro --db data/sqlite/fireant_macro.sqlite --retries 2 --retry-sleep 15 --drop-total-pct 0.05 --keep-ratio 0.90 $RCLONE --notify-telegram fail --command \".venv/bin/python scripts/fetch/fireant_macro.py --db data/sqlite/fireant_macro.sqlite --workers 1\" >> logs/cron_fireant_macro.log 2>&1"

CRON_MACRO_HISTORY="30 1 * * * cd /var/www/valuation && bash automation/safe_run.sh --name macro_history --db data/sqlite/macro_history.sqlite --retries 2 --retry-sleep 15 --drop-total-pct 0.05 --keep-ratio 0.90 $RCLONE --notify-telegram fail --command \".venv/bin/python scripts/fetch/macro_history.py --db data/sqlite/macro_history.sqlite --workers 1\" >> logs/cron_macro_history.log 2>&1"

# Vietnam economic observations, separate from the Yahoo history job.
CRON_VIETNAM_MACRO="0 8 * * * cd /var/www/valuation && bash automation/safe_run.sh --name vietnam_macro --db data/sqlite/macro_history.sqlite --retries 2 --retry-sleep 20 --drop-total-pct 0.05 --keep-ratio 0.90 $RCLONE --notify-telegram fail --command \".venv/bin/python scripts/fetch/vietnam_macro.py --db data/sqlite/macro_history.sqlite\" >> logs/cron_vietnam_macro.log 2>&1"

# After the 08:00 job: one Telegram message when series fall behind or sources stop answering.
CRON_MACRO_CHECK="30 9 * * * cd /var/www/valuation && .venv/bin/python automation/macro_check.py >> logs/cron_macro_check.log 2>&1"

# Official Vietnam and US economic release dates.
# Off the ten-minute marks: the results job below holds the same database lock.
CRON_ECON_CALENDAR="33 6 * * * cd /var/www/valuation && bash automation/safe_run.sh --name econ_calendar --db data/sqlite/econ_calendar.sqlite --retries 2 --retry-sleep 20 --drop-total-pct 0.50 $RCLONE --notify-telegram fail --command \".venv/bin/python scripts/fetch/econ_calendar.py --db data/sqlite/econ_calendar.sqlite\" >> logs/cron_econ_calendar.log 2>&1"
# Forecasts and results: once a day, then every 10 minutes while a published release has no result.
CRON_ECON_FIGURES="45 6 * * * cd /var/www/valuation && bash automation/safe_run.sh --name econ_figures --db data/sqlite/econ_calendar.sqlite --retries 2 --retry-sleep 20 --drop-total-pct 0.50 $RCLONE --notify-telegram fail --command \".venv/bin/python scripts/fetch/econ_figures.py --db data/sqlite/econ_calendar.sqlite\" >> logs/cron_econ_figures.log 2>&1"
CRON_ECON_RESULTS="*/10 * * * * cd /var/www/valuation && bash automation/safe_run.sh --name econ_figures --db data/sqlite/econ_calendar.sqlite --check-pending --retries 2 --retry-sleep 20 --drop-total-pct 0.50 $RCLONE --command \".venv/bin/python scripts/fetch/econ_figures.py --db data/sqlite/econ_calendar.sqlite\" >> logs/cron_econ_figures.log 2>&1"

# Whole-market download packs, after each financial refresh. Does nothing when the data is unchanged.
CRON_EXPORT_PACKS="20 3,19 * * * cd /var/www/valuation && mkdir -p data/export-jobs && flock -n data/export-jobs/warm.lock .venv/bin/python -m backend.services.export_jobs --warm >> logs/cron_export_packs.log 2>&1"

# Drops download files past their keeping time, also on days nobody makes a new one.
CRON_EXPORT_CLEAN="40 * * * * cd /var/www/valuation && .venv/bin/python -m backend.services.export_jobs --clean >> logs/cron_export_packs.log 2>&1"

# The week's downloads, sent to Telegram on Sunday evening.
CRON_EXPORT_REPORT="0 20 * * 0 cd /var/www/valuation && .venv/bin/python automation/export_report.py >> logs/cron_export_report.log 2>&1"

# ── Weekly jobs ───────────────────────────────────────────────────────────────

# Daily 02:00. Refresh metadata; after the health check passes, regenerate and
# publish the frontend ticker catalogue to GitHub for the website build.
CRON_COMPANY="0 2 * * * cd /var/www/valuation && bash automation/safe_run.sh --name company --db data/sqlite/vci_company.sqlite --retries 2 --retry-sleep 20 --drop-total-pct 0.20 --keep-ratio 0.80 $RCLONE --command \".venv/bin/python scripts/fetch/vci_company.py --db data/sqlite/vci_company.sqlite\" >> logs/cron_vci_company.log 2>&1 && .venv/bin/python scripts/ticker_catalog.py >> logs/cron_vci_company.log 2>&1 && bash automation/publish_ticker_catalog.sh >> logs/cron_vci_company.log 2>&1"

# Sunday 03:00
CRON_FIREANT_BETA="0 3 * * 0 cd /var/www/valuation && bash automation/safe_run.sh --name fireant_beta --db data/sqlite/fireant_macro.sqlite --retries 2 --retry-sleep 20 --drop-total-pct 0.30 --keep-ratio 0.70 $RCLONE --command \".venv/bin/python scripts/fetch/fireant_beta.py --db data/sqlite/fireant_macro.sqlite --workers 1 --delay 1\" >> logs/cron_fireant_beta.log 2>&1"

# ── Monitoring ────────────────────────────────────────────────────────────────


# ── Install ───────────────────────────────────────────────────────────────────

render_crontab() {
  # Preserve unrelated jobs, remove all previous forms of managed fetchers.
  { crontab -l 2>/dev/null || true; } \
    | grep -v -E "scripts[.]sync_standard_data|services[.]export_jobs|automation/export_report\.py|automation/macro_check\.py|vci_screener\.py|vci_stats_financial\.py|vci_technical\.py|vci_shareholders\.py|vci_market_news\.py|fetch_vci_news\.py|fetch_vci_standouts\.py|vci_ratio_daily\.py|update_price_history(\.py)?|backend\.updater\.update_price_history|backend\.updater\.batch_news|telegram_uptime_report\.sh|vci_valuation\.py|vci_foreign\.py|vci_company\.py|vci_financials\.py|fetch_vci\.py|vci_index_history\.py|fireant_macro\.py|fireant_beta\.py|macro_history\.py|vietnam_macro\.py|automation/safe_run\.sh|vci_safe_run\.sh|backend\.updater\.price_history|backend\.updater\.adjusted_prices|backend\.updater\.news" \
    | tr -d '\r' || true

  local line minute hour day month weekday command
  for line in \
    "$CRON_SCREENER" "$CRON_FOREIGN" "$CRON_NEWS" "$CRON_NEWS_INTRADAY" "$CRON_STANDARD" "$CRON_STATS_FINANCIAL" "$CRON_TECHNICAL" \
    "$CRON_PRICE_HISTORY" "$CRON_ADJUSTED_PRICES" "$CRON_RATIO_DAILY" "$CRON_SHAREHOLDERS" \
    "$CRON_INDEX_HISTORY" "$CRON_VALUATION" "$CRON_VALUATION_MORNING" "$CRON_FINANCIALS" "$CRON_FINANCIALS_CATCHUP" \
    "$CRON_NEWS_EVENTS" "$CRON_FIREANT_MACRO" "$CRON_MACRO_HISTORY" "$CRON_VIETNAM_MACRO" "$CRON_MACRO_CHECK" "$CRON_ECON_CALENDAR" "$CRON_ECON_FIGURES" "$CRON_ECON_RESULTS" \
    "$CRON_COMPANY" "$CRON_FIREANT_BETA" "$CRON_EXPORT_PACKS" "$CRON_EXPORT_CLEAN" "$CRON_EXPORT_REPORT"; do
    read -r minute hour day month weekday command <<< "$line"
    printf '%s %s %s %s %s systemd-run --scope --quiet --collect --slice=valuation.slice /bin/bash -lc %q\n' \
      "$minute" "$hour" "$day" "$month" "$weekday" "$command"
  done
}

if [[ $DRY_RUN -eq 1 ]]; then
  render_crontab
else
  mkdir -p /var/www/valuation/logs
  # Render completely before installation; do not replace a live crontab via
  # a pipeline that can install incomplete output if rendering fails.
  cron_file="$(mktemp)"
  trap 'rm -f "$cron_file"' EXIT
  render_crontab > "$cron_file"
  crontab "$cron_file"
  echo "Cron jobs installed successfully."
  crontab -l
fi
