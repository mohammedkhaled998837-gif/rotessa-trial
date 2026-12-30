"""How much of the rota one client carries.

The hours are the minutes actually delivered, so a client whose plan was not met carries less
of the rota than the plan says.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import client_hours_share
from rotessa.errors import InputError
from rotessa.specs.enums import VisitState
from rotessa.store import visits as visit_store
from rotessa.store.database import Database
from rotessa.store.records import Visit
from tests.cli_harness import json_ok, run, seed
from tests.factories import CARER_ID, CLIENT_ID

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))


def a_visit_of(database: Database, *, minutes: int) -> None:
    """A completed visit with the minutes that were delivered."""
    visit_store.insert(
        database,
        Visit(
            id="vis_1",
            client_id=CLIENT_ID,
            plan_visit_id=None,
            carer_id=CARER_ID,
            visit_date=date(2026, 3, 2),
            window_start_minute=9 * 60,
            window_end_minute=9 * 60 + minutes,
            duration_minutes=minutes,
            task="personal care",
            required_skill=None,
            state=VisitState.COMPLETED,
            started_at=CLOCK.now(),
            completed_at=CLOCK.now(),
            minutes_delivered=minutes,
            outcome_note="",
            created_at=CLOCK.now(),
            updated_at=CLOCK.now(),
        ),
    )


def test_the_share_is_of_the_delivered_minutes(database: Database, seeded: None) -> None:
    a_visit_of(database, minutes=120)

    report = client_hours_share.client_hours_share(
        database, start=date(2026, 3, 1), end=date(2026, 3, 31)
    )

    row = report.clients[0]
    assert (row.client_reference, row.visits, row.minutes) == ("CLI-0001", 1, 120)
    assert report.share_bp(row) == 10_000
    assert report.visits == 1


def test_a_visit_nobody_delivered_carries_nothing(database: Database, seeded: None) -> None:
    report = client_hours_share.client_hours_share(
        database, start=date(2026, 3, 1), end=date(2026, 3, 31)
    )

    assert report.clients == ()
    assert report.minutes == 0


def test_a_backwards_window_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        client_hours_share.client_hours_share(
            database, start=date(2026, 4, 1), end=date(2026, 3, 1)
        )


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(
        capsys, "report", "client-hours-share", "--from", "2026-03-01", "--to", "2026-03-31"
    )

    assert rows == []


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys,
        "report",
        "client-hours-share",
        "--from",
        "2026-03-01",
        "--to",
        "2026-03-31",
        "--csv",
    )

    assert status == 0
    assert out.splitlines() == ["client,name,visits,minutes,share_bp"]
