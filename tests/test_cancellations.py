"""The visits that were called off: what counts, and what does not.

A cancelled visit is not a missed one, so the tests pin the state, the minutes, the
reason somebody wrote down, and the two ways the window is read - by the reason given
and by the client who gave it.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import cancellations
from rotessa.errors import InputError
from rotessa.specs.enums import VisitState
from rotessa.store import visits as visit_store
from rotessa.store.database import Database
from rotessa.store.records import Visit
from tests.cli_harness import json_ok, run, seed
from tests.factories import CLIENT_ID, a_visit

CLOCK = FrozenClock(datetime(2026, 4, 20, 18, 0, tzinfo=timezone.utc))
MONDAY = date(2026, 3, 2)


def a_cancelled_visit(
    database: Database,
    *,
    day_on: date = MONDAY,
    minutes: int = 60,
    reason: str = "client in hospital",
    client_id: str = CLIENT_ID,
) -> Visit:
    """A visit somebody called off in advance, with the reason they gave."""
    visit = Visit(
        id=f"vis_cancelled_{day_on.isoformat()}_{minutes}_{reason[:8]}_{client_id}",
        client_id=client_id,
        plan_visit_id=None,
        carer_id=None,
        visit_date=day_on,
        window_start_minute=9 * 60,
        window_end_minute=10 * 60,
        duration_minutes=minutes,
        task="personal care",
        required_skill=None,
        state=VisitState.CANCELLED,
        started_at=None,
        completed_at=None,
        minutes_delivered=None,
        outcome_note=reason,
        created_at=CLOCK.now(),
        updated_at=CLOCK.now(),
    )
    visit_store.insert(database, visit)
    return visit


def test_a_cancelled_visit_is_counted_with_its_minutes_and_reason(
    database: Database, seeded: None
) -> None:
    a_cancelled_visit(database)

    rows = cancellations.cancellations(database, start=date(2026, 3, 1), end=date(2026, 3, 31))

    assert [(row.client_reference, row.minutes, row.reason) for row in rows] == [
        ("CLI-0001", 60, "client in hospital")
    ]


def test_a_missed_visit_is_not_a_cancellation(database: Database, seeded: None) -> None:
    a_visit(database, CLOCK.now(), day_on=MONDAY, state=VisitState.MISSED)

    rows = cancellations.cancellations(database, start=date(2026, 3, 1), end=date(2026, 3, 31))

    assert rows == []


def test_a_visit_outside_the_window_is_left_out(database: Database, seeded: None) -> None:
    a_cancelled_visit(database, day_on=date(2026, 4, 6))

    rows = cancellations.cancellations(database, start=date(2026, 3, 1), end=date(2026, 3, 31))

    assert rows == []


def test_the_reasons_add_up_the_most_care_lost_first(database: Database, seeded: None) -> None:
    a_cancelled_visit(database, day_on=date(2026, 3, 2), minutes=30, reason="client in hospital")
    a_cancelled_visit(database, day_on=date(2026, 3, 3), minutes=60, reason="carer sickness")
    a_cancelled_visit(database, day_on=date(2026, 3, 4), minutes=30, reason="carer sickness")

    summary = cancellations.summarise(
        cancellations.cancellations(database, start=date(2026, 3, 1), end=date(2026, 3, 31))
    )

    assert summary.visits == 3
    assert summary.minutes == 120
    assert summary.average_minutes == 40
    assert [(reason.reason, reason.visits, reason.minutes) for reason in summary.reasons] == [
        ("carer sickness", 2, 90),
        ("client in hospital", 1, 30),
    ]


def test_a_visit_with_no_reason_says_so(database: Database, seeded: None) -> None:
    a_cancelled_visit(database, reason="")

    rows = cancellations.cancellations(database, start=date(2026, 3, 1), end=date(2026, 3, 31))

    assert rows[0].reason == "no reason recorded"


def test_the_cancellations_split_per_client(database: Database, seeded: None) -> None:
    a_cancelled_visit(database, day_on=date(2026, 3, 2), minutes=30)
    a_cancelled_visit(database, day_on=date(2026, 3, 3), minutes=30)

    rows = cancellations.cancellations(database, start=date(2026, 3, 1), end=date(2026, 3, 31))
    clients = cancellations.by_client(rows)

    assert [(row.client_reference, row.visits, row.minutes) for row in clients] == [
        ("CLI-0001", 2, 60)
    ]


def test_a_backwards_window_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        cancellations.cancellations(database, start=date(2026, 4, 1), end=date(2026, 3, 1))


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    payload = json_ok(
        capsys, "report", "cancellations", "--from", "2026-03-01", "--to", "2026-03-31"
    )

    assert payload["visits"] == 0
    assert payload["minutes"] == 0
    assert payload["reasons"] == []


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys, "report", "cancellations", "--from", "2026-03-01", "--to", "2026-03-31", "--csv"
    )

    assert status == 0
    assert out.splitlines()[0] == "client,date,minutes,reason"
    assert len(out.splitlines()) == 1


def test_the_reasons_read_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(
        capsys,
        "report",
        "cancellations",
        "--from",
        "2026-03-01",
        "--to",
        "2026-03-31",
        "--by-reason",
    )

    assert rows == []
