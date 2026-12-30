"""The visits that ran longer than they were booked for, and the care nobody billed.

The line between rounding and an overrun is the completion rule's line read the other way
round, so a visit that overran by more than it could have fallen short is listed here.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import visit_overruns
from rotessa.errors import InputError
from rotessa.specs.enums import VisitState
from rotessa.store import visits as visit_store
from rotessa.store.database import Database
from rotessa.store.records import Visit
from tests.cli_harness import json_ok, run, seed
from tests.factories import CARER_ID, CLIENT_ID

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))


def a_visit_of(database: Database, *, booked: int, delivered: int) -> None:
    """A completed visit booked for one length and delivered for another."""
    visit_store.insert(
        database,
        Visit(
            id=f"vis_{booked}_{delivered}",
            client_id=CLIENT_ID,
            plan_visit_id=None,
            carer_id=CARER_ID,
            visit_date=date(2026, 3, 2),
            window_start_minute=9 * 60,
            window_end_minute=9 * 60 + booked,
            duration_minutes=booked,
            task="personal care",
            required_skill=None,
            state=VisitState.COMPLETED,
            started_at=CLOCK.now(),
            completed_at=CLOCK.now(),
            minutes_delivered=delivered,
            outcome_note="",
            created_at=CLOCK.now(),
            updated_at=CLOCK.now(),
        ),
    )


def test_an_overrun_is_priced_at_the_funder_rate(database: Database, seeded: None) -> None:
    a_visit_of(database, booked=60, delivered=90)

    report = visit_overruns.visit_overruns(database, start=date(2026, 3, 1), end=date(2026, 3, 31))

    row = report.clients[0]
    assert (row.visits, row.extra_minutes) == (1, 30)
    assert row.value_cents == 1_200
    assert report.value_cents == 1_200


def test_a_visit_that_finished_on_time_is_not_an_overrun(database: Database, seeded: None) -> None:
    a_visit_of(database, booked=60, delivered=60)

    report = visit_overruns.visit_overruns(database, start=date(2026, 3, 1), end=date(2026, 3, 31))

    assert report.clients == ()


def test_a_few_minutes_over_is_rounding(database: Database, seeded: None) -> None:
    a_visit_of(database, booked=60, delivered=63)

    report = visit_overruns.visit_overruns(database, start=date(2026, 3, 1), end=date(2026, 3, 31))

    assert report.clients == ()
    assert not visit_overruns.overrun_is_material(60, 63)


def test_a_backwards_window_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        visit_overruns.visit_overruns(database, start=date(2026, 4, 1), end=date(2026, 3, 1))


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(capsys, "report", "visit-overruns", "--from", "2026-03-01", "--to", "2026-03-31")

    assert rows == []


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys, "report", "visit-overruns", "--from", "2026-03-01", "--to", "2026-03-31", "--csv"
    )

    assert status == 0
    assert out.splitlines() == ["client,name,visits,extra_minutes,value_cents"]
