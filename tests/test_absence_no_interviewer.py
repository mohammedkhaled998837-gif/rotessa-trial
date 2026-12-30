"""Return to work conversations with nobody named."""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import absence_no_interviewer
from rotessa.errors import InputError
from rotessa.specs.enums import AbsenceKind
from rotessa.store import absences as absence_store
from rotessa.store.database import Database
from rotessa.store.records import Absence
from tests.cli_harness import json_ok, run, seed
from tests.factories import CARER_ID, Window

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))
WINDOW: Window = {"start": date(2026, 1, 1), "end": date(2026, 1, 31)}


def an_absence(database: Database, *, absence_id: str, notes: str, interviewed_by: str) -> None:
    """One spell off, with whatever was written about the conversation."""
    absence_store.insert(
        database,
        Absence(
            id=absence_id,
            carer_id=CARER_ID,
            kind=AbsenceKind.SICKNESS,
            starts_on=date(2026, 1, 5),
            ends_on=date(2026, 1, 9),
            reason="flu",
            return_to_work_on=date(2026, 1, 10),
            interviewed_by=interviewed_by,
            interview_notes=notes,
            created_at=CLOCK.now(),
            created_by="office",
        ),
    )


def test_an_interview_with_no_name_is_listed(database: Database, seeded: None) -> None:
    an_absence(
        database,
        absence_id="abs_1",
        notes="back on light duties for a week",
        interviewed_by=" ",
    )

    report = absence_no_interviewer.absence_no_interviewer(database, **WINDOW)

    assert [row.carer_reference for row in report.rows] == ["CAR-001"]
    assert report.rows[0].ended_on == date(2026, 1, 9)
    assert report.interviewed == 1


def test_an_interview_with_a_name_is_left_out(database: Database, seeded: None) -> None:
    an_absence(
        database,
        absence_id="abs_2",
        notes="back on light duties for a week",
        interviewed_by="Ruth Adeyemi",
    )

    report = absence_no_interviewer.absence_no_interviewer(database, **WINDOW)

    assert report.rows == ()
    assert report.interviewed == 1


def test_an_absence_with_no_interview_is_not_counted(database: Database, seeded: None) -> None:
    an_absence(database, absence_id="abs_3", notes="", interviewed_by="")

    report = absence_no_interviewer.absence_no_interviewer(database, **WINDOW)

    assert report.rows == ()
    assert report.interviewed == 0


def test_a_backwards_window_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        absence_no_interviewer.absence_no_interviewer(
            database, start=date(2026, 2, 1), end=date(2026, 1, 1)
        )


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(
        capsys,
        "report",
        "absence-no-interviewer",
        "--from",
        "2026-01-01",
        "--to",
        "2026-01-31",
    )

    assert rows == []


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys,
        "report",
        "absence-no-interviewer",
        "--from",
        "2026-01-01",
        "--to",
        "2026-01-31",
        "--csv",
    )

    assert status == 0
    assert out.splitlines()[0] == "carer_reference,kind,starts_on,ended_on"
