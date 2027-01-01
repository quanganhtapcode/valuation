"""Says inside Excel, Stata and ZIP downloads that they come from our website; CSV files hold only data."""
from __future__ import annotations

from backend.db import ROOT
from backend.services.export_labels import localized

SITE = "quanganh.org"
URL = "https://stock.quanganh.org"
STATA_LABEL = f"Downloaded from {URL}"  # Stata allows 80 characters
EMAIL = "quanganh.ibd@gmail.com"
ASSETS = ROOT / "backend" / "assets"  # each PNG is its SVG (290 x 80) at three times the size
LOGO_SIZE = (232, 64)  # pixels
LOGO_TOP = 8  # space above it; the rows leave more below, as Excel draws them lower on some screens
BANNER_ROWS, ROW_HEIGHT = 3, 23  # points: 92 pixels together


def line() -> str:
    return localized(f"Tải từ {SITE} ({URL})", f"Downloaded from {SITE} ({URL})")


def _picture():
    from openpyxl.drawing.image import Image
    from openpyxl.drawing.spreadsheet_drawing import AnchorMarker, OneCellAnchor
    from openpyxl.drawing.xdr import XDRPositiveSize2D
    from openpyxl.utils.units import pixels_to_EMU

    path = ASSETS / localized("banner-vi.png", "banner-en.png")

    class Picture(Image):
        """openpyxl needs Pillow only to measure a picture, and the size here is known."""

        def __init__(self):
            self.ref, self.format = path, "png"
            self.width, self.height = LOGO_SIZE
            self.anchor = OneCellAnchor(_from=AnchorMarker(rowOff=pixels_to_EMU(LOGO_TOP)),
                                        ext=XDRPositiveSize2D(*map(pixels_to_EMU, LOGO_SIZE)))

        def _data(self):
            return path.read_bytes()

    return Picture()


def banner(sheet) -> None:
    """The logo with the website's name over the first three rows, as in Vietcap's workbooks. Call before any other row."""
    from openpyxl.styles import PatternFill

    for row in range(1, BANNER_ROWS + 1):
        sheet.row_dimensions[row].height = ROW_HEIGHT
        sheet.row_dimensions[row].fill = PatternFill("solid", fgColor="FFFFFF")  # no grid around the logo
        sheet.append([])
    sheet.add_image(_picture())
    sheet.marked = True


def _contact(sheet) -> None:
    """Two empty rows, then who made the file, in the plain style of Vietcap's contact lines."""
    from openpyxl.cell import WriteOnlyCell
    from openpyxl.styles import Font

    bold = Font(name="Calibri", size=11, bold=True)
    blue = Font(name="Calibri", size=11, color="0563C1", underline="single")
    sheet.append([])
    sheet.append([])
    for text, font, link in ((localized("Liên hệ", "Contact"), bold, None), (SITE, bold, None),
                             (f"Website: {URL.removeprefix('https://')}", blue, URL),
                             (f"Email: {EMAIL}", blue, f"mailto:{EMAIL}")):
        cell = WriteOnlyCell(sheet, text)
        cell.font = font
        if link and sheet.parent.write_only:
            cell.hyperlink = link
            cell.font = font  # a link brings a style of its own
        sheet.append([cell])
        if link and not sheet.parent.write_only:  # only a cell already in the sheet keeps its link
            sheet.cell(sheet.max_row, 1).hyperlink = link
            sheet.cell(sheet.max_row, 1).font = font


def mark_workbook(book) -> None:
    """Call last, before saving: contact lines under each table with a banner, page footers and file properties."""
    for sheet in book.worksheets:
        sheet.oddFooter.left.text = SITE
        if getattr(sheet, "marked", False):
            _contact(sheet)
    book.properties.creator = SITE
    book.properties.description = line()
