"""Says inside Excel, Stata and ZIP downloads that they come from our website; CSV files hold only data."""
from __future__ import annotations

from backend.db import ROOT
from backend.services.export_labels import localized

SITE = "quanganh.org"
URL = "https://stock.quanganh.org"
STATA_LABEL = f"Downloaded from {URL}"  # Stata allows 80 characters
LOGO = ROOT / "frontend-next" / "public" / "apple-touch-icon.png"
LOGO_SIZE = 88  # pixels
BANNER_ROWS = 3


def line() -> str:
    return localized(f"Tải từ {SITE} ({URL})", f"Downloaded from {SITE} ({URL})")


def _logo():
    from openpyxl.drawing.image import Image

    class Logo(Image):
        """openpyxl needs Pillow only to measure a picture, and the size here is known."""

        def __init__(self):
            self.ref, self.format, self.anchor = LOGO, "png", "A1"
            self.width = self.height = LOGO_SIZE

        def _data(self):
            return LOGO.read_bytes()

    return Logo()


def _text(sheet, value: str, *, indent: int = 0, **font):
    from openpyxl.cell import WriteOnlyCell
    from openpyxl.styles import Alignment, Font

    cell = WriteOnlyCell(sheet, value)
    cell.font = Font(name="Calibri", **font)
    cell.alignment = Alignment(horizontal="left", vertical="center", indent=indent)
    return cell


def banner(sheet) -> None:
    """The logo and name in the first three rows, where Vietcap's workbooks have theirs. Call before any other row."""
    for row in range(1, BANNER_ROWS + 1):
        sheet.row_dimensions[row].height = 25
    if LOGO.is_file():
        sheet.add_image(_logo())
    sheet.append([])
    sheet.append([_text(sheet, SITE, indent=11, size=18, bold=True, color="00308C")])
    sheet.append([])
    sheet.marked = True


def mark_workbook(book) -> None:
    """Call last, before saving: contact lines under each table with a banner, page footers and file properties."""
    for sheet in book.worksheets:
        sheet.oddFooter.left.text = SITE
        if getattr(sheet, "marked", False):
            sheet.append([])
            sheet.append([_text(sheet, localized("Liên hệ", "Contact"), size=11, bold=True)])
            sheet.append([_text(sheet, SITE, size=11, bold=True)])
            sheet.append([_text(sheet, f"Website: {URL}", size=11)])
    book.properties.creator = SITE
    book.properties.description = line()
