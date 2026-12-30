"""How many carer days each month lost to absence.

Days are counted inside the month they fall in, so an absence across two months is split between
them.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import absence_days
from rotessa.errors import InputError
from rotessa.specs.enums import AbsenceKind
from rotessa.store import absences as absence_store
from rotessa.store.database import Database
from rotessa.store.records import Absence
from tests.cli_harness import json_ok, run, seed
from tests.factories import CARER_ID, Window

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))

WINDOW: Window = {"start": date(2026, 1, 1), "end": date(2026, 2, 28)}


def an_absence(database: Database, *, suffix: str, starts_on: date, ends_on: date | None) -> None:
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
            return_to_work_on=None,
            interviewed_by="manager",
            interview_notes="",
            created_at=CLOCK.now(),
            created_by="manager",
        ),
    )


def test_an_absence_across_two_months_is_split_between_them(
    database: Database, seeded: None
) -> None:
    an_absence(database, suffix="a", starts_on=date(2026, 1, 28), ends_on=date(2026, 2, 4))

    report = absence_days.absence_days(database, **WINDOW)

    assert [month.days_lost for month in report.months] == [4, 4]
    assert report.days_lost == 8


def test_an_open_absence_counts_up_to_the_end_of_its_month(
    database: Database, seeded: None
) -> None:
    an_absence(database, suffix="b", starts_on=date(2026, 2, 25), ends_on=None)

    report = absence_days.absence_days(database, **WINDOW)

    february = report.months[1]
    assert february.open_absences == 1
    assert february.days_lost == 4
    assert february.carers == 1


def test_a_month_with_no_absence_counts_as_zero(database: Database, seeded: None) -> None:
    an_absence(database, suffix="c", starts_on=date(2026, 1, 5), ends_on=date(2026, 1, 6))

    report = absence_days.absence_days(database, **WINDOW)

    assert [month.absences for month in report.months] == [1, 0]
    assert report.months[1].average_days is None


def test_a_backwards_window_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        absence_days.absence_days(database, start=date(2026, 3, 1), end=date(2026, 2, 1))


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(capsys, "report", "absence-days", "--from", "2026-01-01", "--to", "2026-02-28")

    assert [row["month"] for row in rows] == ["2026-01", "2026-02"]


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys, "report", "absence-days", "--from", "2026-01-01", "--to", "2026-02-28", "--csv"
    )

    assert status == 0
    assert out.splitlines()[0] == ("month,absences,days_lost,carers,open_absences,average_days")
