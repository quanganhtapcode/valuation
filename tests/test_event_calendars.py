from datetime import datetime, timedelta, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

from flask import Blueprint, Flask

from automation.update_event_calendars import refresh
from backend.routes.market.events import register
from backend.services.event_snapshots import save_snapshot
from backend.services.international_calendar import parse_fed_calendar, parse_release_calendar


class EventCalendarTest(unittest.TestCase):
    def setUp(self):
        directory = self.enterContext(TemporaryDirectory())
        self.enterContext(patch.dict(
            'os.environ', {'EVENT_SNAPSHOT_DB_PATH': str(Path(directory) / 'events.sqlite')},
        ))
        app = Flask(__name__)
        blueprint = Blueprint('test_market', __name__, url_prefix='/api/market')
        register(blueprint)
        app.register_blueprint(blueprint)
        self.client = app.test_client()

    def test_international_uses_vietnam_day_and_preserves_last_success(self):
        fed = parse_fed_calendar(
            '<a>2026 FOMC Meetings</a>'
            '<div class="fomc-meeting__month"><strong>December</strong></div>'
            '<div class="fomc-meeting__date">8-9*</div>'
        )
        previous = datetime.now(timezone.utc) - timedelta(hours=2)
        save_snapshot('Fed', fed, previous)
        with self.assertLogs('automation.update_event_calendars', 'ERROR'):
            self.assertFalse(refresh('Fed', Mock(side_effect=OSError('offline'))))
        response = self.client.get('/api/market/international-events?date=20261210')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json['events'][0]['startsAt'], '2026-12-09T19:00:00+00:00')
        self.assertEqual(response.json['sources']['Fed'], {'updatedAt': previous.isoformat(), 'stale': True})
        self.assertEqual(response.json['sources']['BLS'], {'updatedAt': None, 'stale': True})
        self.assertEqual(self.client.get('/api/market/international-events?date=20261209').json['events'], [])

    def test_domestic_empty_snapshot_does_not_call_vietcap(self):
        save_snapshot('vci:20261207:20261213', [], datetime.now(timezone.utc))
        url = '/api/market/events?fromDate=20261207&toDate=20261213'
        with patch('backend.routes.market.events._fetch_events') as upstream:
            self.assertEqual(self.client.get(url).json, [])
            self.assertEqual(self.client.get(url + '&includeSnapshot=1').json['events'], [])
            upstream.assert_not_called()

    def test_release_calendar_replaces_rescheduled_uid_and_handles_dst(self):
        ics = """BEGIN:VCALENDAR
BEGIN:VEVENT
SUMMARY:Consumer Price Index
DTSTART;TZID=America/New_York:20260715T083000
UID:cpi
END:VEVENT
BEGIN:VEVENT
SUMMARY:Consumer Price Index
DTSTART:20260716T123000Z
UID:cpi
END:VEVENT
BEGIN:VEVENT
SUMMARY:The Employment Situation
DTSTART;TZID=America/New_York:20261204T083000
UID:jobs
END:VEVENT
END:VCALENDAR"""
        releases = parse_release_calendar('BLS', ics)
        self.assertEqual([(item['kind'], item['startsAt']) for item in releases], [
            ('cpi', '2026-07-16T12:30:00+00:00'), ('jobs', '2026-12-04T13:30:00+00:00'),
        ])

    def test_returns_503_until_an_international_source_syncs(self):
        self.assertEqual(self.client.get('/api/market/international-events?date=20261210').status_code, 503)
        self.assertEqual(self.client.get('/api/market/international-events?date=20260230').status_code, 400)
