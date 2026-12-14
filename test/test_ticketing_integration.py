"""Integration test for seven cooperating ticketing operations."""

from datetime import datetime, timedelta

from ticketing import SessionDraft, Ticketing, TicketRequest


def test_activity_to_check_in_workflow(tmp_path):
    now = datetime(2030, 1, 1, 10)
    starts = now + timedelta(days=3)
    service = Ticketing(tmp_path / "workflow.sqlite3", lambda: now)
    service.seed_demo_users()

    venues = [("A101", starts), ("A102", starts + timedelta(days=1))]
    drafts = [
        SessionDraft(
            venue, time, 2, (("普通票", 0, 2),), time + timedelta(hours=2),
        )
        for venue, time in venues
    ]
    event, (session, second) = service.create_event_with_sessions(
        1, "实验四集成测试活动", drafts,
    )
    service.submit_review(1, event)
    with service.connection() as db:
        assert db.execute(
            "SELECT status FROM events WHERE id = ?", (event,)
        ).fetchone()["status"] == "pending"
    service.review(2, event, True)
    visible = service.list_sessions(3, keyword="实验四集成测试活动")
    assert {row["session_id"] for row in visible} == {session, second}

    kind = service.ticket_types(3, session)[0]["id"]
    code, = service.register(3, session, [TicketRequest(kind, "参与者")])
    service.assign_checker(1, 4, session)
    service.clock = lambda: starts
    assert service.preview_check_in(4, session, code) == ("参与者", "普通票")
    assert service.my_tickets(3)[0]["checked_at"] is None
    assert service.check_in(4, session, code) == ("参与者", starts.isoformat())

    with service.connection() as db:
        row = db.execute(
            "SELECT r.status, t.checked_at, t.session_id FROM tickets t "
            "JOIN registrations r ON r.id = t.registration_id "
            "WHERE t.code = ?", (code,),
        ).fetchone()
    assert tuple(row) == ("checked_in", starts.isoformat(), session)
