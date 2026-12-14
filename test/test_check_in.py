"""Test the check-in method against controlled SQLite states."""

from datetime import datetime
import pytest
from ticketing import AlreadyCheckedIn, RuleError, Ticketing

CHECK_IN = datetime(2030, 1, 4, 10)
END = datetime(2030, 1, 4, 12)


@pytest.fixture
def service(tmp_path):
    """Set up tickets directly so each test exercises only check-in."""
    ticketing = Ticketing(tmp_path / "check-in.sqlite3", lambda: CHECK_IN)
    ticketing.seed_demo_users()
    with ticketing.connection(write=True) as db:
        db.execute(
            "INSERT INTO events VALUES (1, 1, '测试活动', 'published')"
        )
        db.executemany(
            "INSERT INTO sessions (id, event_id, venue, starts_at, ends_at, "
            "capacity) VALUES (?, 1, ?, ?, ?, 2)",
            [
                (1, "A101", CHECK_IN.isoformat(), END.isoformat()),
                (2, "A102", CHECK_IN.isoformat(), END.isoformat()),
            ],
        )
        db.execute(
            "INSERT INTO ticket_types (id, session_id, name, price_cents, "
            "capacity) VALUES (1, 1, '普通票', 0, 2)"
        )
        db.execute("INSERT INTO registrations VALUES (1, 3, 1, 'registered')")
        db.executemany(
            "INSERT INTO tickets (registration_id, session_id, "
            "ticket_type_id, holder_name, price_cents, code) "
            "VALUES (1, 1, 1, ?, 0, ?)",
            [("参与者", "primary"), ("同行者", "companion")],
        )
        db.executemany(
            "INSERT INTO checker_assignments VALUES (4, ?)", [(1,), (2,)]
        )
    return ticketing


def test_valid_ticket_records_attendance(service):
    name, checked_at = service.check_in(4, 1, "primary")

    assert (name, checked_at) == ("参与者", CHECK_IN.isoformat())
    with service.connection() as db:
        assert db.execute(
            "SELECT checked_at FROM tickets WHERE code = 'primary'"
        ).fetchone()["checked_at"] == checked_at
        assert db.execute(
            "SELECT status FROM registrations WHERE id = 1"
        ).fetchone()["status"] == "checked_in"


def test_duplicate_check_in_preserves_original_time(service):
    service.check_in(4, 1, "primary")
    service.clock = lambda: datetime(2030, 1, 4, 10, 5)

    with pytest.raises(AlreadyCheckedIn) as error:
        service.check_in(4, 1, "primary")

    assert error.value.first_checked_at == "2030-01-04 10:00:00"
    with service.connection() as db:
        assert db.execute(
            "SELECT COUNT(*) FROM operation_logs WHERE action = '检票签到'"
        ).fetchone()[0] == 1


@pytest.mark.parametrize(
    ("session_id", "code"),
    [(1, "unknown"), (2, "primary")],
    ids=["unknown-code", "wrong-session"],
)
def test_missing_ticket_is_rejected(service, session_id, code):
    with pytest.raises(RuleError, match="找不到本场次的对应票据"):
        service.check_in(4, session_id, code)


@pytest.mark.parametrize(
    "setup",
    [
        "DELETE FROM checker_assignments WHERE session_id = 1",
        "UPDATE sessions SET cancelled_at = starts_at WHERE id = 1",
        "UPDATE events SET status = 'unlisted' WHERE id = 1",
    ],
    ids=["unauthorized", "cancelled-session", "unlisted-event"],
)
def test_closed_or_unauthorized_session_is_rejected(service, setup):
    with service.connection(write=True) as db:
        db.execute(setup)
    with pytest.raises(RuleError, match="无权检票或该场次未发布"):
        service.check_in(4, 1, "primary")


def test_participant_cannot_check_in_their_own_ticket(service):
    with pytest.raises(RuleError, match="当前账号无权执行此操作"):
        service.check_in(3, 1, "primary")

    with service.connection() as db:
        ticket = db.execute(
            "SELECT checked_at FROM tickets WHERE code = 'primary'"
        ).fetchone()
    assert ticket["checked_at"] is None


def test_cancelled_registration_is_rejected(service):
    with service.connection(write=True) as db:
        db.execute(
            "UPDATE registrations SET status = 'cancelled' WHERE id = 1"
        )
    with pytest.raises(RuleError, match="票据已失效"):
        service.check_in(4, 1, "primary")


def test_check_in_is_rejected_at_exact_end_time(service):
    service.clock = lambda: END
    with pytest.raises(RuleError, match="场次已结束"):
        service.check_in(4, 1, "primary")


def test_two_tickets_on_one_order_can_check_in_independently(service):
    service.check_in(4, 1, "primary")
    next_time = datetime(2030, 1, 4, 10, 5)
    service.clock = lambda: next_time

    attendee = service.check_in(4, 1, "companion")
    assert attendee == ("同行者", next_time.isoformat())
    with service.connection() as db:
        times = [
            row["checked_at"]
            for row in db.execute("SELECT checked_at FROM tickets ORDER BY id")
        ]
    assert times == [CHECK_IN.isoformat(), next_time.isoformat()]
