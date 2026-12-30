"""Which carers are away now.

An absence is open when it has no end date as of the day the report is run.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import absence_open
from rotessa.specs.enums import AbsenceKind
from rotessa.store import absences as absence_store
from rotessa.store.database import Database
from rotessa.store.records import Absence
from tests.cli_harness import json_ok, run, seed
from tests.factories import CARER_ID

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))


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


def test_an_absence_with_no_end_date_is_open(database: Database, seeded: None) -> None:
    an_absence(database, suffix="a", starts_on=date(2026, 2, 20), ends_on=None)

    report = absence_open.absence_open(database, as_of=date(2026, 3, 1))

    assert report.carers == 1
    assert report.rows[0].days_away == 10
    assert report.no_return_date == 1


def test_a_closed_absence_is_not_counted(database: Database, seeded: None) -> None:
    an_absence(database, suffix="b", starts_on=date(2026, 2, 1), ends_on=date(2026, 2, 5))

    report = absence_open.absence_open(database, as_of=date(2026, 3, 1))

    assert report.rows == ()
    assert report.longest_days == 0


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(capsys, "report", "absence-open", "--as-of", "2026-03-01")

    assert rows == []


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(capsys, "report", "absence-open", "--as-of", "2026-03-01", "--csv")

    assert status == 0
    assert out.splitlines()[0] == ("carer_reference,kind,starts_on,days_away,return_to_work_on")
