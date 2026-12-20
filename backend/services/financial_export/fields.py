"""Which financial statement fields to export, in Vietcap order, with labels."""

import logging
from backend.services.export_labels import language, localized
import io
import json
import re
import sqlite3
from functools import lru_cache
from backend.r2 import get_r2_client

logger = logging.getLogger(__name__)



from backend.db import ROOT



FINANCIAL_TABLES = (
    ("balance_sheet", "balance_sheet", "Balance Sheet"),
    ("income_statement", "income_statement", "Income Statement"),
    ("cash_flow", "cash_flow", "Cash Flow"),
    ("note", "note", "Note"),
)


FINANCIAL_TABLE_BY_ID = {item[0]: item for item in FINANCIAL_TABLES}


STOCK_METRICS_TABLE = ("stock_metrics", "stock_metrics", "Stock Metrics")


STOCK_METRICS_HISTORY_TABLE = ("stock_metrics_history", "stock_metrics_history", "Stock Metrics History")


STOCK_METRIC_COLUMNS = (
    ("period_date", "Kỳ dữ liệu", "text"),
    ("pe", "P/E", "multiple"),
    ("pb", "P/B", "multiple"),
    ("pe_ssi", "pe_ssi", "multiple"),
    ("pe_vietcap", "pe_vietcap", "multiple"),
    ("pb_ssi", "pb_ssi", "multiple"),
    ("pb_vietcap", "pb_vietcap", "multiple"),
    ("ps", "P/S", "multiple"),
    ("price_to_cash_flow", "P/CF", "multiple"),
    ("ev_to_ebitda", "EV/EBITDA", "multiple"),
    ("roe", "ROE", "percent"),
    ("roa", "ROA", "percent"),
    ("roic", "ROIC", "percent"),
    ("gross_margin", "Biên lợi nhuận gộp", "percent"),
    ("ebit_margin", "Biên EBIT", "percent"),
    ("pre_tax_margin", "Biên lợi nhuận trước thuế", "percent"),
    ("after_tax_margin", "Biên lợi nhuận sau thuế", "percent"),
    ("debt_to_equity", "Nợ/Vốn chủ sở hữu", "multiple"),
    ("financial_leverage", "Đòn bẩy tài chính", "multiple"),
    ("current_ratio", "Hệ số thanh toán hiện hành", "multiple"),
    ("quick_ratio", "Hệ số thanh toán nhanh", "multiple"),
    ("cash_ratio", "Hệ số tiền mặt", "multiple"),
    ("asset_turnover", "Vòng quay tài sản", "multiple"),
    ("day_sale_outstanding", "Số ngày thu tiền bình quân", "number"),
    ("days_inventory_outstanding", "Số ngày tồn kho bình quân", "number"),
    ("days_payable_outstanding", "Số ngày trả tiền bình quân", "number"),
    ("dividend_yield", "Tỷ suất cổ tức", "percent"),
    ("market_cap", "Vốn hóa thị trường", "number"),
    ("shares", "Số cổ phiếu lưu hành", "number"),
    ("net_interest_margin", "NIM", "percent"),
    ("cir", "CIR", "percent"),
    ("car", "CAR", "percent"),
    ("casa_ratio", "CASA", "percent"),
    ("npl", "Nợ xấu (NPL)", "percent"),
    ("ldr", "LDR", "percent"),
    ("loans_growth", "Tăng trưởng tín dụng", "percent"),
    ("deposit_growth", "Tăng trưởng tiền gửi", "percent"),
)


VIETCAP_TEMPLATE_FIELDS_CACHE: dict[str, dict[str, tuple[tuple[str, str, int], ...]]] = {}


FINANCIAL_META_COLUMNS = {
    "ticker", "period_kind", "year_report", "quarter_report", "length_report",
    "public_date", "create_date", "update_date", "fetched_at",
}


FINANCIAL_METADATA_HEADERS = [
    "Mã cổ phiếu", "Loại kỳ", "Năm", "Quý", "Kỳ tính (tháng)", "Ngày công bố",
]


CSV_METADATA_HEADERS = [
    "ticker", "period_kind", "year", "quarter", "period_months", "public_date",
]


BANK_SYMBOLS = {
    "VCB", "BID", "CTG", "TCB", "MBB", "ACB", "VPB", "HDB", "SHB", "STB",
    "TPB", "LPB", "MSB", "OCB", "EIB", "ABB", "NAB", "PGB", "VAB", "VIB",
    "SSB", "BAB", "KLB", "BVB", "KBS", "SGB", "NVB",
}


BANK_ONLY_METRICS = frozenset({
    "net_interest_margin", "cir", "car", "casa_ratio", "npl", "ldr",
    "loans_growth", "deposit_growth",
})




def selected_bank_tickers(tickers: list[str]) -> set[str]:
    """Use the security catalog's explicit bank classification, with a legacy fallback."""
    flags = {}
    try:
        payload = json.loads((ROOT / "frontend-next/public/ticker_data.json").read_text())
        for item in payload.get("tickers", []):
            if isinstance(item, dict) and isinstance(item.get("isbank"), bool):
                flags[str(item.get("symbol", "")).upper()] = item["isbank"]
    except (OSError, ValueError, AttributeError):
        pass
    return {ticker.upper() for ticker in tickers
            if flags.get(ticker.upper(), ticker.upper() in BANK_SYMBOLS)}




def bank_metric_expression(field: str, value: str, banks: set[str], ticker_column: str) -> str:
    if field in BANK_ONLY_METRICS:
        symbols = ",".join("'" + ticker.replace("'", "''") + "'" for ticker in sorted(banks))
        value = f"CASE WHEN UPPER({ticker_column}) IN ({symbols}) THEN {value} ELSE NULL END" if symbols else "NULL"
    return f"{value} AS {quote_identifier(field)}"




# Vietcap's standard income-statement hierarchy for banks. The order matches the
# Financials tab, while zero-only fields are still excluded per export scope.
BANK_INCOME_FIELDS = (
    "isb27", "isb25", "isb26", "isb30", "isb28", "isb29", "isb31", "isb32",
    "isb33", "isb36", "isb34", "isb35", "isb37", "isb38", "isb39", "isb40",
    "isb41", "isa16", "isa19", "isa17", "isa18", "isa20", "isa21", "isa22",
    "isa23", "isa24",
)


NORMAL_INCOME_FIELDS = (
    "isa1", "isa2", "isa3", "isa4", "isa5", "isa6", "isa7", "isa8",
    "isa102", "isa9", "isa10", "isa11", "isa14", "isa12", "isa13", "isa15",
    "isa16", "isa19", "isa17", "isa18", "isa20", "isa21", "isa22", "isa23",
    "isa24",
)


BANK_BALANCE_FIELDS = (
    "bsa53",
    *(f"bsb{code}" for code in range(97, 111)),
    "bsa43", "bsa44", "bsa45", "bsa46", "bsa47",
    "bsa29", "bsa30", "bsa31", "bsa32", "bsa33", "bsa34", "bsa35",
    "bsa36", "bsa37", "bsa38", "bsa40", "bsa41", "bsa42",
    "bsa49", "bsa50", "bsa51", "bsa52",
    "bsa54",
    *(f"bsb{code}" for code in range(111, 118)),
    "bsa78", *(f"bsb{code}" for code in range(118, 122)),
    "bsa80", "bsa81", "bsa82", "bsa83", "bsa84", "bsa85", "bsa90",
    "bsa210", "bsa96",
)


BANK_CASH_FLOW_FIELDS = (
    *(f"cfb{code}" for code in range(75, 82)), "cfb106",
    "cfa43", "cfa9",
    *(f"cfb{code}" for code in range(48, 65)), "cfa18",
    "cfa19", "cfa20", "cfb67", "cfb68", "cfb69", "cfa23", "cfa24", "cfa25", "cfa26",
    "cfa27", "cfa28", "cfa29", "cfa30", "cfa31", "cfa32", "cfa34", "cfa35", "cfa36", "cfa37", "cfa38",
)




def quote_identifier(identifier: str) -> str:
    """Quote SQLite identifiers derived from a table schema."""
    return f'"{identifier.replace(chr(34), chr(34) * 2)}"'




def financial_field_entries(section: str | None = None) -> list[dict]:
    path = ROOT / "config" / "vci_field_codes.json"
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return []
    if section is not None:
        return payload.get(section.upper(), [])
    return [entry for entries in payload.values() for entry in entries]




def financial_labels(section: str | None = None) -> dict[str, str]:
    labels: dict[str, str] = {}
    title_key = localized("titleVi", "titleEn")
    for entry in financial_field_entries(section):
        field = str(entry.get("field") or "").lower()
        title = str(entry.get(title_key) or "").strip()
        if field and title and title.upper() != field.upper():
            labels[field] = title
    return labels




@lru_cache(maxsize=1)
def vietcap_field_hierarchy() -> dict[str, dict[str, int]]:
    """Return Vietcap's statement nesting levels keyed by statement field."""
    path = ROOT / "config" / "vci_field_codes.json"
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {}
    return {
        section: {
            str(entry.get("field") or "").lower(): int(entry.get("level") or 1)
            for entry in entries
            if entry.get("field")
        }
        for section, entries in payload.items()
        if isinstance(entries, list)
    }




def vietcap_template_fields(
    connection: sqlite3.Connection,
    ticker: str,
    use_data_matching: bool,
) -> dict[str, tuple[tuple[str, str, int], ...]]:
    """Read the exact visible field sequence from Vietcap's source workbook.

    The schema includes many conditional fields.  A source workbook is the only
    reliable way to know which of those Vietcap exposes for a given company.
    """
    ticker = ticker.upper()
    cached = VIETCAP_TEMPLATE_FIELDS_CACHE.get(ticker)
    if cached is not None:
        return cached

    r2_client = get_r2_client()
    if not r2_client.is_configured:
        return {}
    downloaded = r2_client.download_excel(ticker)
    content = downloaded.get("content") if downloaded.get("success") else None
    if not isinstance(content, bytes):
        return {}

    try:
        from openpyxl import load_workbook

        # Matching rows to database fields requires random cell access; these
        # source workbooks are small enough to keep in memory.
        workbook = load_workbook(io.BytesIO(content), read_only=False, data_only=False)
    except Exception:
        logger.warning("Could not use Vietcap workbook as template for %s", ticker)
        return {}

    try:
        payload = json.loads((ROOT / "config" / "vci_field_codes.json").read_text(encoding="utf-8"))
    except Exception:
        return {}

    template_sheets = {
        "balance_sheet": ("Balance Sheet", "BALANCE_SHEET"),
        "income_statement": ("Income Statement", "INCOME_STATEMENT"),
        "cash_flow": ("Cash Flow", "CASH_FLOW"),
        "note": ("Note", "NOTE"),
    }
    result: dict[str, tuple[tuple[str, str, int], ...]] = {}
    try:
        for table, (sheet_name, section) in template_sheets.items():
            if sheet_name not in workbook.sheetnames:
                continue
            entries = payload.get(section, [])
            if not isinstance(entries, list):
                continue
            worksheet = workbook[sheet_name]
            fields_by_label: dict[str, list[str]] = {}
            for entry in entries:
                label = str(entry.get("titleVi") or "").strip()
                field = str(entry.get("field") or "").lower()
                if label and field:
                    fields_by_label.setdefault(label, []).append(field)

            fields = [
                row[1] for row in connection.execute(f"PRAGMA table_info({table})")
                if row[1] not in FINANCIAL_META_COLUMNS
            ]
            quoted_fields = ", ".join(f"{quote_identifier(field)}" for field in fields)
            db_rows = connection.execute(
                f"SELECT year_report, quarter_report, {quoted_fields} FROM {table} "
                "WHERE ticker = ?",
                [ticker],
            ).fetchall()
            db_values = {
                (int(row[0]), int(row[1] or 0)): dict(zip(fields, row[2:]))
                for row in db_rows
            }
            period_columns: list[tuple[int, tuple[int, int]]] = []
            for column in range(2, worksheet.max_column + 1):
                value = worksheet.cell(11, column).value
                if isinstance(value, (int, float)):
                    period_columns.append((column, (int(value), 0)))
                    continue
                match = re.fullmatch(r"Q([1-4])\s+(\d{4})", str(value or "").strip())
                if match:
                    period_columns.append((column, (int(match.group(2)), int(match.group(1)))))

            last_template_row = next(
                (
                    row_index - 1 for row_index in range(12, worksheet.max_row + 1)
                    if str(worksheet.cell(row_index, 1).value or "").strip() == "Liên Hệ"
                ),
                worksheet.max_row,
            )
            rows: list[tuple[str, str, int]] = []
            used_fields: set[str] = set()
            label_occurrences: dict[str, int] = {}
            for row_index in range(12, worksheet.max_row + 1):
                label = str(worksheet.cell(row_index, 1).value or "").strip()
                if not label:
                    continue
                candidates = fields_by_label.get(label, [])
                occurrence = label_occurrences.get(label, 0)
                label_occurrences[label] = occurrence + 1
                source_values = {
                    period: worksheet.cell(row_index, column).value
                    for column, period in period_columns
                }
                has_source_data = any(value is not None for value in source_values.values())
                if not has_source_data and not candidates:
                    continue
                field = candidates[occurrence] if occurrence < len(candidates) else None

                best_field = None
                best_score = 0
                # Bank workbooks use several labels that differ from the shared
                # field map. Match those statements by historical data vectors.
                # Note labels already map one-to-one, so avoid a costly scan of
                # its 1,400-column schema.
                if use_data_matching and table != "note":
                    for candidate in fields:
                        if candidate in used_fields:
                            continue
                        matches = comparisons = mismatches = 0
                        for period, source_value in source_values.items():
                            db_row = db_values.get(period)
                            if db_row is None or source_value is None:
                                continue
                            db_value = db_row.get(candidate)
                            comparisons += 1
                            try:
                                equal = abs(float(source_value or 0) - float(db_value or 0)) < 0.5
                            except (TypeError, ValueError):
                                equal = source_value == db_value
                            if equal:
                                matches += 1
                            else:
                                mismatches += 1
                        if comparisons and not mismatches and matches > best_score:
                            best_field, best_score = candidate, matches
                if best_field is not None:
                    field = best_field
                if field and field not in used_fields:
                    rows.append((field, label, 0))
                    used_fields.add(field)
                elif use_data_matching and row_index <= last_template_row:
                    style = worksheet.cell(row_index, 1)
                    indent = int(style.alignment.indent or 0)
                    level = 1 if style.font.bold else max(2, indent // 2 + 1)
                    rows.append((f"__template_blank_{table}_{row_index}", label, level))
            if rows:
                result[table] = tuple(rows)
    finally:
        workbook.close()
    if result:
        VIETCAP_TEMPLATE_FIELDS_CACHE[ticker] = result
    return result




@lru_cache(maxsize=1)
def vietcap_field_order() -> dict[str, list[str]]:
    """Read the same statement-field ordering used by Vietcap's workbooks."""
    path = ROOT / "config" / "vci_field_codes.json"
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {}
    return {
        section: [str(entry.get("field") or "").lower() for entry in entries if entry.get("field")]
        for section, entries in payload.items()
        if isinstance(entries, list)
    }




def database_financial_labels(connection: sqlite3.Connection, section: str | None = None) -> dict[str, str]:
    """Use stored mapping labels for fields not covered by the static VCI map."""
    try:
        rows = connection.execute(
            """
            SELECT field, CASE WHEN ? = 'en' THEN COALESCE(NULLIF(title_en, ''), full_title_en)
                               ELSE COALESCE(NULLIF(title_vi, ''), full_title_vi) END
            FROM statement_metrics
            WHERE (? IS NULL OR section = ?)
            """,
            (language(), section.upper() if section else None, section.upper() if section else None),
        )
        return {
            str(field).lower(): str(label).strip()
            for field, label in rows
            if field and label and str(label).strip().lower() != str(field).strip().lower()
        }
    except sqlite3.Error:
        return {}




def is_empty_financial_value(value: object) -> bool:
    """Treat numeric zeroes returned as numbers or text as empty cells."""
    if value is None:
        return True
    if isinstance(value, str):
        normalized = value.strip().replace(",", "")
        if not normalized:
            return True
        try:
            return float(normalized) == 0
        except ValueError:
            return False
    return value == 0




def visible_financial_fields(
    connection: sqlite3.Connection,
    table: str,
    fields: list[str],
    period_clause: str,
    period_params: list[int | str],
) -> list[str]:
    """Keep only columns that contain at least one non-zero value in this export."""
    if not fields:
        return []
    checks = ", ".join(
        f"MAX(CASE WHEN f.{quote_identifier(field)} IS NOT NULL "
        f"AND f.{quote_identifier(field)} != 0 THEN 1 ELSE 0 END)"
        for field in fields
    )
    row = connection.execute(
        f"SELECT {checks} FROM {table} f "
        f"JOIN selected_financial_tickers t ON t.ticker = f.ticker "
        f"WHERE {period_clause}",
        period_params,
    ).fetchone()
    return [field for field, has_value in zip(fields, row or ()) if has_value]




def all_selected_tickers_are_banks(connection: sqlite3.Connection) -> bool:
    tickers = [row[0] for row in connection.execute("SELECT ticker FROM selected_financial_tickers")]
    return bool(tickers) and all(str(ticker).upper() in BANK_SYMBOLS for ticker in tickers)




def selected_financial_tickers(connection: sqlite3.Connection) -> list[str]:
    return [str(row[0]).upper() for row in connection.execute(
        "SELECT ticker FROM selected_financial_tickers ORDER BY ticker"
    )]




def reconciled_financial_fields(
    connection: sqlite3.Connection,
    table: str,
    period_clause: str,
    period_params: list[int | str],
) -> list[str]:
    """Include verified fields that older Vietcap workbook layouts may omit."""
    available = {row[1] for row in connection.execute(f"PRAGMA table_info({table})")}
    fields = [
        entry["field"].lower()
        for entry in financial_field_entries(table)
        if entry.get("source") and entry["source"] != "fallback_code"
        and entry.get("field", "").lower() in available
        and entry.get("titleVi")
        and entry["titleVi"].lower() != entry["field"].lower()
    ]
    return visible_financial_fields(connection, table, fields, period_clause, period_params)




def export_fields(connection: sqlite3.Connection, table: str, period_clause: str, period_params: list[int | str]) -> list[str]:
    fields = [
        row[1] for row in connection.execute(f"PRAGMA table_info({table})")
        if row[1] not in FINANCIAL_META_COLUMNS
    ]
    selected_tickers = selected_financial_tickers(connection)
    if table == "income_statement" and len(selected_tickers) == 1:
        available = set(fields)
        template = BANK_INCOME_FIELDS if all_selected_tickers_are_banks(connection) else NORMAL_INCOME_FIELDS
        # Match the original Vietcap workbook: show its canonical income rows,
        # including legitimate zeroes such as diluted EPS.
        ordered = [field for field in template if field in available]
        return list(dict.fromkeys(ordered + reconciled_financial_fields(
            connection, table, period_clause, period_params,
        )))
    if len(selected_tickers) == 1 and table in {"balance_sheet", "cash_flow"}:
        is_bank = all_selected_tickers_are_banks(connection)
        if table == "balance_sheet":
            official_order = BANK_BALANCE_FIELDS if is_bank else vietcap_field_order().get("BALANCE_SHEET", [])
        else:
            official_order = BANK_CASH_FLOW_FIELDS if is_bank else vietcap_field_order().get("CASH_FLOW", [])
        visible = set(visible_financial_fields(connection, table, fields, period_clause, period_params))
        ordered = [field for field in official_order if field in visible]
        return list(dict.fromkeys(ordered + reconciled_financial_fields(
            connection, table, period_clause, period_params,
        )))
    return visible_financial_fields(connection, table, fields, period_clause, period_params)
