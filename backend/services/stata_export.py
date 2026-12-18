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


def write_statement(target, fields, rows, labels):
    """Write a single statement across all tickers with bounded memory."""
    from datetime import date
    import struct

    import pandas as pd
    from pandas.io.stata import StataWriterUTF8

    # A fixed schema keeps the representation identical across batches, including
    # sparse columns and ticker codes with leading zeroes. Pandas writes the DTA
    # metadata, Unicode labels, native daily date format and missing-value codes.
    seed = pd.DataFrame([["X" * 16, "QUARTER", 2000, float("nan"), pd.NaT] +
                         [float("nan")] * (len(fields) - 5)], columns=fields)
    epoch = date(1960, 1, 1)

    class StatementWriter(StataWriterUTF8):
        def _write_data(self, records):
            self._update_map("data")
            self._write_bytes(b"<data>")
            missing = records["quarter"][0]
            packer = struct.Struct(self._byteorder + "16s7si" + "d" * (len(fields) - 3))
            if packer.size != records.dtype.itemsize:
                raise ValueError("Unexpected Stata statement schema")
            count = 0
            buffer = bytearray()
            for ticker, kind, year, quarter, _, published, *values in rows:
                symbol = ticker.encode("utf-8")
                if len(symbol) > 16 or kind not in ("YEAR", "QUARTER"):
                    raise ValueError("Invalid statement identifier")
                day = str(published or "")[:10]
                try:
                    public_date = (date.fromisoformat(day) - epoch).days if day != "1970-01-01" else missing
                except ValueError:
                    public_date = missing
                buffer.extend(packer.pack(symbol, kind.encode("ascii"), year,
                                          missing if kind == "YEAR" else quarter, public_date,
                                          *(missing if v is None else float(v) for v in values)))
                count += 1
                if len(buffer) >= 1024 * 1024:
                    self._write_bytes(bytes(buffer))
                    buffer.clear()
            self._write_bytes(bytes(buffer))
            self._write_bytes(b"</data>")
            # The filtered row count is only known after consuming the SQL cursor.
            self.nobs = count
            stream = self.handles.handle
            end = stream.tell()
            stream.seek(0)
            self._write_header(data_label=self._data_label, time_stamp=self._time_stamp)
            stream.seek(end)

    variable_labels = {key: str(value)[:80] for key, value in labels.items() if key in fields and value}
    StatementWriter(target, seed, version=118, write_index=False, convert_dates={"public_date": "td"},
                    variable_labels=variable_labels).write_file()
