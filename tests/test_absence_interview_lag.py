"""How long after a carer comes back the return-to-work interview happens.

The lag runs from the day the absence ended to the day the interview was held, and an absence that
ended with nothing recorded is counted apart rather than as a lag of zero.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import absence_interview_lag
from rotessa.errors import InputError
from rotessa.specs.enums import AbsenceKind
from rotessa.store import absences as absence_store
from rotessa.store.database import Database
from rotessa.store.records import Absence
from tests.cli_harness import json_ok, run, seed
from tests.factories import CARER_ID, Window

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))

WINDOW: Window = {"start": date(2026, 3, 1), "end": date(2026, 3, 31)}


def an_absence(
    database: Database,
    *,
    starts_on: date | None = None,
    ends_on: date | None = date(2026, 3, 6),
    interviewed_on: date | None = date(2026, 3, 9),
    key: str = "1",
) -> None:
    """One absence, with the day the interview was held if it was."""
    absence_store.insert(
        database,
        Absence(
            id=f"abs_{key}",
            carer_id=CARER_ID,
            kind=AbsenceKind.SICKNESS,
            starts_on=starts_on or (ends_on or date(2026, 3, 6)) - timedelta(days=2),
            ends_on=ends_on,
            reason="flu",
            return_to_work_on=interviewed_on,
            interviewed_by="manager" if interviewed_on else "",
            interview_notes="",
            created_at=CLOCK.now(),
            created_by="manager",
        ),
    )


def test_the_interview_is_counted_from_the_return(database: Database, seeded: None) -> None:
    an_absence(database)

    report = absence_interview_lag.absence_interview_lag(database, **WINDOW)

    assert report.rows[0].days == 3
    assert report.rows[0].carer_reference == "CAR-001"
    assert report.median_days == 3
    assert report.owing == ()


def test_an_absence_that_ended_owing_an_interview_is_counted_apart(
    database: Database, seeded: None
) -> None:
    an_absence(database, interviewed_on=None)

    report = absence_interview_lag.absence_interview_lag(database, **WINDOW)

    assert report.rows[0].days is None
    assert len(report.owing) == 1
    assert report.median_days is None


def test_an_absence_still_open_is_not_in_the_list(database: Database, seeded: None) -> None:
    an_absence(database, ends_on=None, interviewed_on=None)

    assert absence_interview_lag.absence_interview_lag(database, **WINDOW).rows == ()


def test_the_slowest_interview_comes_first(database: Database, seeded: None) -> None:
    an_absence(database, ends_on=date(2026, 3, 4), interviewed_on=date(2026, 3, 6), key="1")
    an_absence(database, ends_on=date(2026, 3, 10), interviewed_on=date(2026, 3, 25), key="2")

    report = absence_interview_lag.absence_interview_lag(database, **WINDOW)

    assert [row.days for row in report.rows] == [15, 2]
    assert report.median_days == 8


def test_a_backwards_window_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        absence_interview_lag.absence_interview_lag(
            database, start=date(2026, 4, 1), end=date(2026, 3, 1)
        )


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(
        capsys, "report", "absence-interview-lag", "--from", "2026-03-01", "--to", "2026-03-31"
    )

    assert rows == []


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys,
        "report",
        "absence-interview-lag",
        "--from",
        "2026-03-01",
        "--to",
        "2026-03-31",
        "--csv",
    )

    assert status == 0
    assert out.splitlines()[0] == ("carer_reference,carer_name,kind,ends_on,interviewed_on,days")
