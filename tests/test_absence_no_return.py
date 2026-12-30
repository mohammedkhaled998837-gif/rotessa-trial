"""Which absences ended without a return to work being recorded.

An absence counts when it ended inside the window and no return to work day is recorded.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import absence_no_return
from rotessa.errors import InputError
from rotessa.specs.enums import AbsenceKind
from rotessa.store import absences as absence_store
from rotessa.store.database import Database
from rotessa.store.records import Absence
from tests.cli_harness import json_ok, run, seed
from tests.factories import CARER_ID, Window

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))

WINDOW: Window = {"start": date(2026, 1, 1), "end": date(2026, 2, 28)}


def an_absence(
    database: Database,
    *,
    suffix: str,
    starts_on: date,
    ends_on: date | None,
    return_to_work_on: date | None = None,
) -> None:
    """One absence for the seeded carer."""
    absence_store.insert(
        database,
        Absence(
            id=f"abs_{suffix}",
            carer_id=CARER_ID,
            kind=AbsenceKind.SICKNESS,
            starts_on=starts_on,
            ends_on=ends_on,
            reason="flu",
            return_to_work_on=return_to_work_on,
            interviewed_by="manager",
            interview_notes="",
            created_at=CLOCK.now(),
            created_by="manager",
        ),
    )


def test_an_ended_absence_with_no_return_is_counted(database: Database, seeded: None) -> None:
    an_absence(database, suffix="a", starts_on=date(2026, 1, 5), ends_on=date(2026, 1, 9))

    report = absence_no_return.absence_no_return(database, **WINDOW, as_of=date(2026, 2, 1))

    assert report.absences == 1
    assert report.rows[0].days_since == 23
    assert report.oldest_days == 23


def test_an_absence_with_a_return_recorded_is_not_counted(database: Database, seeded: None) -> None:
    an_absence(
        database,
        suffix="b",
        starts_on=date(2026, 1, 5),
        ends_on=date(2026, 1, 9),
        return_to_work_on=date(2026, 1, 12),
    )

    report = absence_no_return.absence_no_return(database, **WINDOW, as_of=date(2026, 2, 1))

    assert report.rows == ()


def test_an_open_absence_is_not_counted(database: Database, seeded: None) -> None:
    an_absence(database, suffix="c", starts_on=date(2026, 2, 20), ends_on=None)

    report = absence_no_return.absence_no_return(database, **WINDOW, as_of=date(2026, 3, 1))

    assert report.rows == ()


def test_a_backwards_window_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        absence_no_return.absence_no_return(
            database, start=date(2026, 3, 1), end=date(2026, 2, 1), as_of=date(2026, 3, 1)
        )


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(
        capsys, "report", "absence-no-return", "--from", "2026-01-01", "--to", "2026-02-28"
    )

    assert rows == []


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys,
        "report",
        "absence-no-return",
        "--from",
        "2026-01-01",
        "--to",
        "2026-02-28",
        "--csv",
    )

    assert status == 0
    assert out.splitlines()[0] == "carer_reference,kind,ended_on,days_since"
