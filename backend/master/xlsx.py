"""Write very long tables to .xlsx row by row, straight into the ZIP file.

About six times faster than openpyxl's write-only mode, with flat memory use.
"""

from __future__ import annotations

import math
import re
import zipfile
from datetime import date
from functools import lru_cache
from xml.sax.saxutils import escape

SHEET_ROWS = 1_048_576  # Excel's own limit, header included
CELL_CHARS = 32_767
_ILLEGAL = re.compile("[\x00-\x08\x0b\x0c\x0e-\x1f\ufffe\uffff\ud800-\udfff]")
_MAIN = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
_RELS = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
_PACKAGE = "http://schemas.openxmlformats.org/package/2006"
_TYPE = "application/vnd.openxmlformats-officedocument.spreadsheetml"
_HEAD = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'


# Cell styles, by their place in styles.xml; a column takes the number format of its name.
PLAIN, HEADER, LABEL, INFO = range(4)
FORMATS = {"#,##0": 4, "#,##0.00": 5, "dd/mm/yyyy": 6}
_DAY_ZERO = date(1899, 12, 30).toordinal()


def column_letter(number: int) -> str:
    letters = ""
    while number:
        number, rest = divmod(number - 1, 26)
        letters = chr(65 + rest) + letters
    return letters


@lru_cache(maxsize=20_000)
def _day(value: str) -> int | None:
    try:
        return date.fromisoformat(value[:10]).toordinal() - _DAY_ZERO
    except ValueError:
        return None


class Book:
    """The look of the site's other workbooks: blue headers, frozen and with a filter.

    ``info`` is a block of (label, value) above the table, ``above`` rows of headers over the column names.
    """

    def __init__(self, path, header: list[str], **options):
        self.zip = zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED, compresslevel=1)
        self.names: list[str] = []
        self.cut = 0  # texts longer than Excel allows
        self._rows = 0
        self._sheet = None
        self.table(header, **options)

    @property
    def sheets(self) -> int:
        return len(self.names)

    def table(self, header: list[str], *, name: str = "Data", formats: list[str] | None = None,
              widths: list[float] | None = None, info=(), above=(), frozen: int = 0) -> None:
        """Start another table on a sheet of its own."""
        self._end_sheet()
        self.header, self.name, self.part = header, name, 0
        self.formats = [FORMATS.get(item, PLAIN) for item in formats or [""] * len(header)]
        self.widths = widths or [max(12, min(40, len(title) + 5)) for title in header]
        self.info, self.above, self.frozen = list(info), list(above), frozen
        self._new_sheet()

    def _text(self, value: str, style: str = "") -> str:
        if len(value) > CELL_CHARS:
            value = value[:CELL_CHARS]
            self.cut += 1
        # Stored as text, so a value starting with "=" is never run as a formula.
        return f'<c{style} t="inlineStr"><is><t xml:space="preserve">{escape(_ILLEGAL.sub("", value))}</t></is></c>'

    def _cell(self, value, style: int = PLAIN) -> str:
        if value is None:
            return "<c/>"
        if style == FORMATS["dd/mm/yyyy"] and isinstance(value, str) and (day := _day(value)) is not None and day > 60:
            return f'<c s="{style}"><v>{day}</v></c>'
        if isinstance(value, int) and abs(value) < 10 ** 15 or isinstance(value, float) and math.isfinite(value):
            return f'<c s="{style}"><v>{value!r}</v></c>' if style else f"<c><v>{value!r}</v></c>"
        # Excel keeps 15 digits; longer numbers stay exact as text.
        return self._text(value.hex() if isinstance(value, bytes) else str(value))

    def _new_sheet(self) -> None:
        self._end_sheet()
        self.part += 1
        # Excel allows 31 characters in a sheet name.
        self.names.append(self.name[:31] if self.part == 1 else f"{self.name[:26]} {self.part}")
        top = [f'<row>{self._text(label, f' s="{LABEL}"')}{self._text(value, f' s="{INFO}"')}</row>' for label, value in self.info]
        if top:
            top.append("<row/>")
        top += [f'<row ht="48" customHeight="1">{"".join(self._text(title, f' s="{HEADER}"') for title in titles)}</row>'
                for titles in (*self.above, self.header)]
        self._rows = self._top = len(top)
        corner = f"{column_letter(self.frozen + 1)}{self._top + 1}"
        columns = "".join(f'<col min="{n}" max="{n}" width="{width:g}" customWidth="1"/>' for n, width in enumerate(self.widths, 1))
        self._sheet = self.zip.open(f"xl/worksheets/sheet{self.sheets}.xml", "w", force_zip64=True)
        self._sheet.write(
            f'{_HEAD}<worksheet xmlns="{_MAIN}"><sheetViews><sheetView workbookViewId="0">'
            f'<pane {f'xSplit="{self.frozen}" ' if self.frozen else ""}ySplit="{self._top}" topLeftCell="{corner}" '
            f'activePane="{"bottomRight" if self.frozen else "bottomLeft"}" state="frozen"/></sheetView></sheetViews>'
            f'<cols>{columns}</cols><sheetData>{"".join(top)}'.encode())

    def _end_sheet(self) -> None:
        if self._sheet:
            table = f"A{self._top}:{column_letter(len(self.header))}{self._rows}"
            self._sheet.write(f'</sheetData><autoFilter ref="{table}"/></worksheet>'.encode())
            self._sheet.close()
            self._sheet = None

    def add(self, row) -> None:
        if self._rows == SHEET_ROWS:
            self._new_sheet()
        self._sheet.write(f"<row>{''.join(map(self._cell, row, self.formats))}</row>".encode())
        self._rows += 1

    def close(self) -> None:
        self._end_sheet()
        numbers = range(1, self.sheets + 1)
        styles = self.sheets + 1
        parts = {
            "xl/workbook.xml": f'<workbook xmlns="{_MAIN}" xmlns:r="{_RELS}"><sheets>'
            + "".join(f'<sheet name="{escape(name, {chr(34): "&quot;"})}" sheetId="{n}" r:id="rId{n}"/>' for n, name in enumerate(self.names, 1)) + "</sheets></workbook>",
            "xl/_rels/workbook.xml.rels": f'<Relationships xmlns="{_PACKAGE}/relationships">'
            + "".join(f'<Relationship Id="rId{n}" Type="{_RELS}/worksheet" Target="worksheets/sheet{n}.xml"/>' for n in numbers)
            + f'<Relationship Id="rId{styles}" Type="{_RELS}/styles" Target="styles.xml"/></Relationships>',
            "xl/styles.xml": f'<styleSheet xmlns="{_MAIN}"><numFmts count="1"><numFmt numFmtId="164" formatCode="dd/mm/yyyy"/></numFmts>'
            '<fonts count="3"><font><sz val="11"/><name val="Calibri"/></font>'
            '<font><b/><sz val="11"/><color rgb="FFFFFFFF"/><name val="Calibri"/></font><font><sz val="12"/><name val="Calibri"/></font></fonts>'
            '<fills count="3"><fill><patternFill patternType="none"/></fill><fill><patternFill patternType="gray125"/></fill>'
            '<fill><patternFill patternType="solid"><fgColor rgb="FF00308C"/></patternFill></fill></fills>'
            '<borders count="1"><border/></borders><cellStyleXfs count="1"><xf/></cellStyleXfs>'
            '<cellXfs count="7"><xf xfId="0"/>'
            '<xf xfId="0" fontId="1" fillId="2" applyFont="1" applyFill="1" applyAlignment="1">'
            '<alignment horizontal="center" vertical="center" wrapText="1"/></xf>'
            '<xf xfId="0" fontId="1" fillId="2" applyFont="1" applyFill="1"/><xf xfId="0" fontId="2" applyFont="1"/>'
            '<xf xfId="0" numFmtId="3" applyNumberFormat="1"/><xf xfId="0" numFmtId="4" applyNumberFormat="1"/>'
            '<xf xfId="0" numFmtId="164" applyNumberFormat="1" applyAlignment="1"><alignment horizontal="center"/></xf></cellXfs>'
            '<cellStyles count="1"><cellStyle name="Normal" xfId="0" builtinId="0"/></cellStyles></styleSheet>',
            "_rels/.rels": f'<Relationships xmlns="{_PACKAGE}/relationships">'
            f'<Relationship Id="rId1" Type="{_RELS}/officeDocument" Target="xl/workbook.xml"/></Relationships>',
            "[Content_Types].xml": f'<Types xmlns="{_PACKAGE}/content-types">'
            '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
            f'<Override PartName="/xl/workbook.xml" ContentType="{_TYPE}.sheet.main+xml"/>'
            f'<Override PartName="/xl/styles.xml" ContentType="{_TYPE}.styles+xml"/>'
            + "".join(f'<Override PartName="/xl/worksheets/sheet{n}.xml" ContentType="{_TYPE}.worksheet+xml"/>' for n in numbers)
            + "</Types>",
        }
        for name, xml in parts.items():
            self.zip.writestr(name, _HEAD + xml)
        self.zip.close()
