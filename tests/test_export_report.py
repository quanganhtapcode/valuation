import unittest
from datetime import datetime

from automation.export_report import render
from automation.earnings_alert import TELEGRAM_SAFE_LENGTH

WEEK = datetime(2026, 12, 20, 20), datetime(2026, 12, 27, 20)


def row(ip="1.2.3.4", items="FPT", kind="financials", query="scope=ticker", years="2017-2025", at="2026-12-26 14:05:09"):
    return {"ip": ip, "country": "VN", "kind": kind, "items": items, "format": "xlsx", "years": years, "query": query, "at": at}


class ExportReportTests(unittest.TestCase):
    def test_groups_by_address_and_names_the_whole_market(self):
        text = render(*WEEK, [row(), row(), row("5.6.7.8", "HOSE,HNX,UPCOM", "vietcap", "scope=market", "")], [row()])
        self.assertIn("<b>3</b> lượt từ <b>2</b> IP", text)
        self.assertIn("7 ngày trước đó: 1 lượt", text)
        self.assertIn("• 14:05 26/12: FPT · Báo cáo tài chính · XLSX · 2017-2025 (×2)", text)
        self.assertIn("• 14:05 26/12: Toàn thị trường · Excel gốc Vietcap · XLSX", text)

    def test_latest_file_first_with_its_first_and_last_time(self):
        text = render(*WEEK, [row(at="2026-12-21 09:00:00"), row(items="VCB", at="2026-12-22 10:00:00"),
                              row(at="2026-12-23 11:30:00")], [])
        self.assertIn("• 11:30 23/12: FPT · Báo cáo tài chính · XLSX · 2017-2025 (×2, lần đầu 09:00 21/12)", text)
        self.assertLess(text.index("23/12: FPT"), text.index("22/12: VCB"))

    def test_visitor_text_is_escaped_and_the_message_fits(self):
        rows = [row(f"10.0.0.{n}", f"<b>{n}{'&' * 200}", years=str(k)) for n in range(40) for k in range(9)]
        text = render(*WEEK, rows, [])
        self.assertLess(len(text), TELEGRAM_SAFE_LENGTH)
        self.assertNotIn("<b>0", text)
        self.assertIn("IP khác", text)

    def test_quiet_day(self):
        self.assertIn("Không có lượt tải nào", render(*WEEK, [], []))


if __name__ == "__main__":
    unittest.main()
