"""Regression tests for defects found during the Lab 4 code review."""

import csv
from datetime import datetime, timedelta
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from unittest import TestCase

root = Path(__file__).resolve().parents[1]
source = root / "code"
if not (source / "ticketing.py").is_file():
    source = root / "project" / "code"
sys.path.insert(0, str(source))

from app import Desktop
from ticketing import RuleError, Ticketing, TicketRequest


class PriceTests(TestCase):
    def test_rejects_fraction_that_would_round_to_a_whole_cent(self):
        with self.assertRaises(RuleError):
            Desktop.parse_price("1.00000000000000000000000000001")

    def test_accepts_whole_cents_with_trailing_zeroes(self):
        self.assertEqual(Desktop.parse_price("19.9900"), 1999)


class WaitlistTests(TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        now = datetime(2030, 1, 1, 10)
        path = Path(folder.name) / "waitlist.sqlite3"
        self.service = Ticketing(path, lambda: now)
        self.service.seed_demo_users()
        self.event, self.session = self.service.create_event(
            1, "测试活动", "A101", now + timedelta(days=3),
            1, [("普通票", 0, 1)],
        )
        self.service.submit_review(1, self.event)
        self.service.review(2, self.event, True)
        kind = self.service.ticket_types(3, self.session)[0]["id"]
        self.service.register(3, self.session, [TicketRequest(kind, "已报名者")])
        self.entry = self.service.join_waitlist(
            5, self.session, [TicketRequest(kind, "候补者")],
        )

    def test_can_leave_waitlist_after_activity_is_unlisted(self):
        self.service.set_event_status(1, self.event, "unlisted", "暂不公开")

        codes = self.service.respond_to_offer(5, self.entry, accept=False)
        self.assertEqual(codes, [])
        self.assertEqual(self.service.my_waitlist(5)[0]["status"], "closed")

    def test_cannot_confirm_existing_offer_after_activity_is_unlisted(self):
        registration = self.service.my_tickets(3)[0]["registration_id"]
        self.service.cancel_registration(3, registration)
        offer = self.service.my_waitlist(5)[0]
        self.assertEqual(offer["status"], "offered")
        self.service.set_event_status(1, self.event, "unlisted", "暂不公开")

        with self.assertRaisesRegex(RuleError, "尚未开放报名"):
            self.service.respond_to_offer(
                5, self.entry, accept=True,
                expected_deadline=offer["deadline"],
            )
        self.assertEqual(len(self.service.my_tickets(5)), 0)


class RosterTests(TestCase):
    def test_export_preserves_last_cent_of_a_large_price(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        path = Path(folder.name)
        now = datetime(2030, 1, 1, 10)
        service = Ticketing(path / "roster.sqlite3", lambda: now)
        service.seed_demo_users()
        event, session = service.create_event(
            1, "测试活动", "A101", now + timedelta(days=3),
            1, [("普通票", 10**18 + 1, 1)],
        )
        service.submit_review(1, event)
        service.review(2, event, True)
        kind = service.ticket_types(3, session)[0]["id"]
        service.register(3, session, [TicketRequest(kind, "已报名者")])

        roster = path / "roster.csv"
        service.export_roster(1, session, roster)
        with roster.open(encoding="utf-8-sig", newline="") as stream:
            exported_price = next(csv.DictReader(stream))["票价（元）"]
        self.assertEqual(exported_price, "10000000000000000.01")
