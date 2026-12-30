"""Which visits were due and never delivered.

A visit is missed when its day is before the day the report is run and it was neither completed nor
cancelled.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import missed_visits
from rotessa.errors import InputError
from rotessa.specs.enums import VisitState
from rotessa.store import visits as visit_store
from rotessa.store.database import Database
from rotessa.store.records import Visit
from tests.cli_harness import json_ok, run, seed
from tests.factories import CLIENT_ID, Window

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))

WINDOW: Window = {"start": date(2026, 1, 1), "end": date(2026, 2, 28)}


def a_visit(
    database: Database, *, suffix: str, on: date, state: VisitState, minutes: int = 60
) -> None:
    """One visit for the seeded client."""
    visit_store.insert(
        database,
        Visit(
            id=f"vis_{suffix}",
            client_id=CLIENT_ID,
            plan_visit_id=None,
            carer_id=None,
            visit_date=on,
            window_start_minute=540,
            window_end_minute=540 + minutes,
            duration_minutes=minutes,
            task="personal care",
            required_skill=None,
            state=state,
            started_at=None,
            completed_at=None,
            minutes_delivered=None,
            outcome_note=None,
            created_at=CLOCK.now(),
            updated_at=CLOCK.now(),
        ),
    )


def test_a_planned_visit_whose_day_passed_is_missed(database: Database, seeded: None) -> None:
    a_visit(database, suffix="a", on=date(2026, 1, 5), state=VisitState.PLANNED, minutes=90)
    a_visit(database, suffix="b", on=date(2026, 1, 6), state=VisitState.COMPLETED)
    a_visit(database, suffix="c", on=date(2026, 1, 7), state=VisitState.CANCELLED)

    report = missed_visits.missed_visits(database, **WINDOW, as_of=date(2026, 3, 1))

    january = report.months[0]
    assert january.missed == 1
    assert january.minutes == 90
    assert january.clients == 1
    assert january.share == pytest.approx(1 / 3)


def test_a_visit_still_ahead_is_not_missed(database: Database, seeded: None) -> None:
    a_visit(database, suffix="d", on=date(2026, 2, 20), state=VisitState.PLANNED)

    report = missed_visits.missed_visits(database, **WINDOW, as_of=date(2026, 2, 1))

    assert report.missed == 0
    assert report.months[1].share == pytest.approx(0.0)


def test_a_backwards_window_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        missed_visits.missed_visits(
            database, start=date(2026, 3, 1), end=date(2026, 2, 1), as_of=date(2026, 3, 1)
        )


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(capsys, "report", "missed-visits", "--from", "2026-01-01", "--to", "2026-02-28")

    assert [row["month"] for row in rows] == ["2026-01", "2026-02"]


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys, "report", "missed-visits", "--from", "2026-01-01", "--to", "2026-02-28", "--csv"
    )

    assert status == 0
    assert out.splitlines()[0] == "month,missed,minutes,hours,clients,visits,share"
