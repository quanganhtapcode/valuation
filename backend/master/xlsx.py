"""Write very long tables to .xlsx row by row, straight into the ZIP file.

About six times faster than openpyxl's write-only mode, with flat memory use.
"""

from __future__ import annotations

import math
import re
import zipfile
from xml.sax.saxutils import escape

SHEET_ROWS = 1_048_576  # Excel's own limit, header included
CELL_CHARS = 32_767
_ILLEGAL = re.compile("[\x00-\x08\x0b\x0c\x0e-\x1f\ufffe\uffff\ud800-\udfff]")
_MAIN = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
_RELS = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
_PACKAGE = "http://schemas.openxmlformats.org/package/2006"
_TYPE = "application/vnd.openxmlformats-officedocument.spreadsheetml"
_HEAD = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'


class Book:
    def __init__(self, path, header: list[str]):
        self.zip = zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED, compresslevel=1)
        self.header = header
        self.sheets = 0
        self.cut = 0  # texts longer than Excel allows
        self._rows = 0
        self._sheet = None
        self._new_sheet()

    def _text(self, value: str, style: str = "") -> str:
        if len(value) > CELL_CHARS:
            value = value[:CELL_CHARS]
            self.cut += 1
        # Stored as text, so a value starting with "=" is never run as a formula.
        return f'<c{style} t="inlineStr"><is><t xml:space="preserve">{escape(_ILLEGAL.sub("", value))}</t></is></c>'

    def _cell(self, value) -> str:
        if value is None:
            return "<c/>"
        if isinstance(value, int) and abs(value) < 10 ** 15 or isinstance(value, float) and math.isfinite(value):
            return f"<c><v>{value!r}</v></c>"
        # Excel keeps 15 digits; longer numbers stay exact as text.
        return self._text(value.hex() if isinstance(value, bytes) else str(value))

    def _new_sheet(self) -> None:
        self._end_sheet()
        self.sheets += 1
        titles = "".join(self._text(name, ' s="1"') for name in self.header)
        self._sheet = self.zip.open(f"xl/worksheets/sheet{self.sheets}.xml", "w", force_zip64=True)
        self._sheet.write(
            f'{_HEAD}<worksheet xmlns="{_MAIN}"><sheetViews><sheetView workbookViewId="0">'
            '<pane ySplit="1" topLeftCell="A2" activePane="bottomLeft" state="frozen"/></sheetView></sheetViews>'
            f'<sheetData><row>{titles}</row>'.encode())
        self._rows = 1

    def _end_sheet(self) -> None:
        if self._sheet:
            self._sheet.write(b"</sheetData></worksheet>")
            self._sheet.close()

    def add(self, row) -> None:
        if self._rows == SHEET_ROWS:
            self._new_sheet()
        self._sheet.write(f"<row>{''.join(map(self._cell, row))}</row>".encode())
        self._rows += 1

    def close(self) -> None:
        self._end_sheet()
        numbers = range(1, self.sheets + 1)
        styles = self.sheets + 1
        parts = {
            "xl/workbook.xml": f'<workbook xmlns="{_MAIN}" xmlns:r="{_RELS}"><sheets>'
            + "".join(f'<sheet name="Data {n}" sheetId="{n}" r:id="rId{n}"/>' for n in numbers) + "</sheets></workbook>",
            "xl/_rels/workbook.xml.rels": f'<Relationships xmlns="{_PACKAGE}/relationships">'
            + "".join(f'<Relationship Id="rId{n}" Type="{_RELS}/worksheet" Target="worksheets/sheet{n}.xml"/>' for n in numbers)
            + f'<Relationship Id="rId{styles}" Type="{_RELS}/styles" Target="styles.xml"/></Relationships>',
            "xl/styles.xml": f'<styleSheet xmlns="{_MAIN}"><fonts count="2"><font><sz val="11"/><name val="Calibri"/></font>'
            '<font><b/><sz val="11"/><name val="Calibri"/></font></fonts>'
            '<fills count="2"><fill><patternFill patternType="none"/></fill><fill><patternFill patternType="gray125"/></fill></fills>'
            '<borders count="1"><border/></borders><cellStyleXfs count="1"><xf/></cellStyleXfs>'
            '<cellXfs count="2"><xf xfId="0"/><xf xfId="0" fontId="1" applyFont="1"/></cellXfs>'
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
