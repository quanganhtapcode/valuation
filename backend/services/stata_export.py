"""Unicode Stata 14+ exports for market and financial datasets."""
import math
import struct
from datetime import date
from itertools import islice

from backend.services.export_labels import stata_labels
from backend.services.mark import STATA_LABEL

DATE_FIELDS = {"date", "time", "tradingDate", "trading_date", "published_date", "public_date"}
EPOCH = date(1960, 1, 1).toordinal()
MISSING = struct.unpack("<d", b"\x00\x00\x00\x00\x00\x00\xe0\x7f")[0]  # how Stata writes "."
TEXT_BYTES = 2045  # longest plain text column in Stata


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
        if name in DATE_FIELDS:
            days = series.astype("string").str[:10]
            frame[name] = pd.to_datetime(days, format="%Y-%m-%d", errors="coerce")
            dates[name] = "td"
        elif series.isna().all():
            if name in {"ticker", "symbol", "period", "title", "exchange", "former_exchange", "floor",
                        "fetched_at", "fetched_at_utc", "viSector", "enSector", "sector", "sector_en",
                        "name", "name_en", "organ_name", "en_organ_name", "source_listing_code"} or name.startswith("icb_"):
                frame[name] = ""
            else:
                frame[name] = float("nan")
    if "quarter" in fields:
        frame["quarter"] = frame["quarter"].astype(float)
    variable_labels = stata_labels(frame.columns, labels) if labels is not None else {}
    frame.to_stata(target, version=118, write_index=False, convert_dates=dates,
                   variable_labels=variable_labels, data_label=STATA_LABEL)


def _stream(target, seed, packed, *, dates, labels):
    """Write the packed rows of a table with the columns of ``seed``, which pandas describes, in flat memory."""
    from pandas.io.stata import StataWriterUTF8

    class Writer(StataWriterUTF8):
        def _write_data(self, records):
            self._update_map("data")
            self._write_bytes(b"<data>")
            count = 0
            buffer = bytearray()
            for row in packed(self._byteorder, records.dtype.itemsize):
                buffer.extend(row)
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

    Writer(target, seed, version=118, write_index=False, convert_dates=dict.fromkeys(dates, "td"),
           variable_labels=labels, data_label=STATA_LABEL).write_file()


def _days(value) -> float:
    try:
        return date.fromisoformat(str(value or "")[:10]).toordinal() - EPOCH
    except ValueError:
        return MISSING


def write_statement(target, fields, rows, labels):
    """Write a single statement across all tickers with bounded memory."""
    import pandas as pd

    # A fixed schema keeps the representation identical across batches, including
    # sparse columns and ticker codes with leading zeroes. Pandas writes the DTA
    # metadata, Unicode labels, native daily date format and missing-value codes.
    seed = pd.DataFrame([["X" * 16, "quarter", 2000, float("nan"), pd.NaT] +
                         [float("nan")] * (len(fields) - 5)], columns=fields)

    def packed(byteorder, size):
        packer = struct.Struct(byteorder + "16s7si" + "d" * (len(fields) - 3))
        if packer.size != size:
            raise ValueError("Unexpected Stata statement schema")
        for ticker, kind, year, quarter, published, *values in rows:
            symbol = ticker.encode("utf-8")
            if len(symbol) > 16 or kind not in ("year", "quarter"):
                raise ValueError("Invalid statement identifier")
            yield packer.pack(symbol, kind.encode("ascii"), year, MISSING if quarter is None else quarter, _days(published),
                              *(MISSING if v is None else float(v) for v in values))

    _stream(target, seed, packed, dates=["published_date"], labels=labels)


def write_long(target, fields, rows, *, labels):
    """Write a table of any length; ``rows`` is called twice, as Stata needs the longest text of each column first."""
    import pandas as pd

    dates = [name for name in fields if name in DATE_FIELDS]
    widths = [0] * len(fields)
    places = [place for place, name in enumerate(fields) if name not in DATE_FIELDS]
    for row in rows():
        for place in places:
            value = row[place]
            if isinstance(value, str) and (size := len(value) if value.isascii() else len(value.encode("utf-8"))) >= widths[place]:
                widths[place] = max(1, size)
    widths = [min(width, TEXT_BYTES) for width in widths]
    seed = pd.DataFrame([[pd.NaT if name in DATE_FIELDS else "X" * width if width else float("nan")
                          for name, width in zip(fields, widths)]], columns=fields)

    def text(value, width):
        data = ("" if value is None else str(value)).encode("utf-8")
        # Cut between letters, never inside one.
        return data if len(data) <= width else data[:width].decode("utf-8", "ignore").encode("utf-8")

    def number(value):
        return float(value) if isinstance(value, (int, float)) and math.isfinite(value) else MISSING

    def packed(byteorder, size):
        packer = struct.Struct(byteorder + "".join(f"{width}s" if width else "d" for width in widths))
        if packer.size != size:
            raise ValueError("Unexpected Stata schema")
        kinds = [(name in DATE_FIELDS, width) for name, width in zip(fields, widths)]
        for row in rows():
            yield packer.pack(*[_days(value) if is_date else text(value, width) if width else number(value)
                                for value, (is_date, width) in zip(row, kinds)])

    _stream(target, seed, packed, dates=dates, labels=stata_labels(fields, labels))
