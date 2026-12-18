"""Unicode Stata 14+ exports for market and financial datasets."""
from itertools import islice


def write_stata(target, fields, rows, *, labels=None):
    import pandas as pd

    # pandas materializes the table and its binary representation in memory.
    limit = 5_000_000 // len(fields)
    records = list(islice(rows, limit + 1))
    if len(records) > limit:
        raise ValueError("Stata export exceeds 5 million cells. Narrow the period or ticker selection.")
    frame = pd.DataFrame.from_records(records, columns=fields)
    dates = {}
    for name in fields:
        series = frame[name]
        if name in {"date", "time", "tradingDate", "trading_date", "published_date", "public_date"}:
            days = series.astype("string").str[:10]
            if name == "public_date" and "period_kind" in fields:
                days = days.replace("1970-01-01", None)
            frame[name] = pd.to_datetime(days, format="%Y-%m-%d", errors="coerce")
            dates[name] = "td"
        elif series.isna().all():
            if name in {"ticker", "symbol", "period_kind", "period_date", "title", "exchange", "floor",
                        "fetched_at", "fetched_at_utc", "viSector", "enSector", "sector", "sector_en",
                        "name", "name_en", "organ_name", "en_organ_name", "source_listing_code"} or name.startswith("icb_"):
                frame[name] = ""
            else:
                frame[name] = float("nan")
    if "quarter" in fields and "period_kind" in fields:
        frame.loc[frame["period_kind"] == "YEAR", "quarter"] = float("nan")
    if "quarter_report" in fields:
        frame["period_kind"] = frame["quarter_report"].map({5: "YEAR"}).fillna("QUARTER")
        frame.loc[frame["quarter_report"] == 5, "quarter_report"] = float("nan")
    variable_labels = {field: str(label)[:80] for field, label in (labels or {}).items()
                       if field in fields and label}
    frame.to_stata(target, version=118, write_index=False, convert_dates=dates,
                   variable_labels=variable_labels)
