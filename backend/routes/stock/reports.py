"""Read published report assets from the VPS on every request."""
from pathlib import Path

from flask import Blueprint, jsonify, send_file

from backend.utils import validate_stock_symbol

PUBLISHED = Path(__file__).resolve().parents[3] / "data" / "stock-reports" / "current"
FONTS = {"report-regular", "report-bold", "report-cn-regular", "report-cn-bold"}


def register(bp: Blueprint) -> None:
    @bp.get("/stocks/<symbol>/thesis")
    def stock_thesis(symbol: str):
        valid, ticker = validate_stock_symbol(symbol)
        if not valid:
            return jsonify(error="Invalid ticker"), 400
        path = PUBLISHED / "thesis" / f"{ticker}.json"
        if not path.is_file():
            return jsonify(error="No published thesis"), 404, {"Cache-Control": "no-store"}
        response = send_file(path, mimetype="application/json", conditional=False, etag=False)
        response.headers["Cache-Control"] = "no-store"
        return response

    @bp.get("/report-fonts/<name>")
    def report_font(name: str):
        if name not in FONTS:
            return jsonify(error="Unknown report font"), 404
        path = PUBLISHED / "fonts" / f"{name}.ttf"
        if not path.is_file():
            return jsonify(error="Font unavailable"), 503
        response = send_file(path, mimetype="font/ttf")
        response.headers["Cache-Control"] = "no-cache, must-revalidate"
        return response
