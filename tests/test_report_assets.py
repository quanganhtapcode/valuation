import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from flask import Blueprint, Flask

from automation import publish_theses
from backend.routes.stock import reports


class ReportAssetsTest(TestCase):
    def test_publish_and_reload(self):
        app = Flask(__name__)
        bp = Blueprint("test_reports", __name__)
        reports.register(bp)
        app.register_blueprint(bp, url_prefix="/api")
        client = app.test_client()
        with TemporaryDirectory() as tmp:
            store = Path(tmp) / "store"
            current = store / "current"
            with patch.object(publish_theses, "STORE", store), patch.object(reports, "PUBLISHED", current):
                publish_theses.publish([], None)
                url = "/api/stocks/fpt/thesis"
                with client.get(url) as response:
                    self.assertEqual(response.headers["Cache-Control"], "no-store")
                    data = response.get_json()
                self.assertEqual(data["symbol"], "FPT")
                self.assertEqual(client.get("/api/stocks/XYZ999/thesis").status_code, 404)
                self.assertEqual(client.get("/api/stocks/../thesis").status_code, 400)
                self.assertEqual(client.get("/api/report-fonts/unknown").status_code, 404)
                with client.get("/api/report-fonts/report-regular") as response:
                    self.assertEqual(response.mimetype, "font/ttf")
                update = Path(tmp) / "FPT.json"
                data["points"][0]["title"]["vi"] = "Bản kiểm thử"
                update.write_text(json.dumps(data))
                publish_theses.publish([update], None)
                with client.get(url) as response:
                    self.assertEqual(response.get_json(), data)
                active = current.resolve()
                update.write_text("{}")
                with self.assertRaises(publish_theses.subprocess.CalledProcessError):
                    publish_theses.publish([update], None)
                self.assertEqual(active, current.resolve())
