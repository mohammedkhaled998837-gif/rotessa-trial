"""Which visits were booked to a carer who was away that day.

A visit counts when it is live, a carer is booked on it, and an absence covers its day.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import visit_during_absence
from rotessa.errors import InputError
from rotessa.specs.enums import AbsenceKind, VisitState
from rotessa.store import absences as absence_store
from rotessa.store import visits as visit_store
from rotessa.store.database import Database
from rotessa.store.records import Absence, Visit
from tests.cli_harness import json_ok, run, seed
from tests.factories import CARER_ID, CLIENT_ID, Window

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))

WINDOW: Window = {"start": date(2026, 1, 1), "end": date(2026, 1, 31)}


def a_visit(database: Database, *, suffix: str, on: date, carer: str | None = CARER_ID) -> None:
    """One visit for the seeded client, with a carer booked or not."""
    visit_store.insert(
        database,
        Visit(
            id=f"vis_{suffix}",
            client_id=CLIENT_ID,
            plan_visit_id=None,
            carer_id=carer,
            visit_date=on,
            window_start_minute=540,
            window_end_minute=600,
            duration_minutes=60,
            task="personal care",
            required_skill=None,
            state=VisitState.ASSIGNED,
            started_at=None,
            completed_at=None,
            minutes_delivered=None,
            outcome_note=None,
            created_at=CLOCK.now(),
            updated_at=CLOCK.now(),
        ),
    )


def an_absence(database: Database, *, starts_on: date, ends_on: date | None) -> None:
    """One absence for the seeded carer."""
    absence_store.insert(
        database,
        Absence(
            id="abs_one",
            carer_id=CARER_ID,
            kind=AbsenceKind.SICKNESS,
            starts_on=starts_on,
            ends_on=ends_on,
            reason="flu",
            return_to_work_on=None,
            interviewed_by="manager",
            interview_notes="",
            created_at=CLOCK.now(),
            created_by="manager",
        ),
    )


def test_a_visit_inside_an_absence_is_reported(database: Database, seeded: None) -> None:
    an_absence(database, starts_on=date(2026, 1, 5), ends_on=date(2026, 1, 9))
    a_visit(database, suffix="a", on=date(2026, 1, 6))
    a_visit(database, suffix="b", on=date(2026, 1, 12))

    report = visit_during_absence.visit_during_absence(database, **WINDOW)

    assert report.visits == 1
    assert report.rows[0].visit_id == "vis_a"
    assert report.rows[0].absence_kind == "sickness"
    assert report.minutes == 60


def test_a_visit_on_an_open_absence_is_reported(database: Database, seeded: None) -> None:
    an_absence(database, starts_on=date(2026, 1, 5), ends_on=None)
    a_visit(database, suffix="c", on=date(2026, 1, 20))

    report = visit_during_absence.visit_during_absence(database, **WINDOW)

    assert report.visits == 1


def test_a_visit_with_no_carer_is_not_reported(database: Database, seeded: None) -> None:
    an_absence(database, starts_on=date(2026, 1, 5), ends_on=None)
    a_visit(database, suffix="d", on=date(2026, 1, 6), carer=None)

    report = visit_during_absence.visit_during_absence(database, **WINDOW)

    assert report.rows == ()


def test_a_backwards_window_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        visit_during_absence.visit_during_absence(
            database, start=date(2026, 2, 1), end=date(2026, 1, 1)
        )


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(
        capsys, "report", "visit-during-absence", "--from", "2026-01-01", "--to", "2026-01-31"
    )

    assert rows == []


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys,
        "report",
        "visit-during-absence",
        "--from",
        "2026-01-01",
        "--to",
        "2026-01-31",
        "--csv",
    )

    assert status == 0
    assert out.splitlines()[0] == ("visit_id,carer_reference,visit_date,minutes,absence_kind")
