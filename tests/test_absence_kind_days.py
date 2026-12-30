"""Which kind of absence took the rota days, month by month.

Days are counted inside the month they fall in; an open absence runs to the month's end.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import absence_kind_days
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
    kind: AbsenceKind,
    starts_on: date,
    ends_on: date | None,
) -> None:
    """One absence for the seeded carer."""
    absence_store.insert(
        database,
        Absence(
            id=f"abs_{suffix}",
            carer_id=CARER_ID,
            kind=kind,
            starts_on=starts_on,
            ends_on=ends_on,
            reason="",
            return_to_work_on=None,
            interviewed_by="manager",
            interview_notes="",
            created_at=CLOCK.now(),
            created_by="manager",
        ),
    )


def test_each_kind_carries_the_days_it_took(database: Database, seeded: None) -> None:
    an_absence(
        database,
        suffix="a",
        kind=AbsenceKind.SICKNESS,
        starts_on=date(2026, 1, 5),
        ends_on=date(2026, 1, 7),
    )
    an_absence(
        database,
        suffix="b",
        kind=AbsenceKind.UNPAID,
        starts_on=date(2026, 1, 20),
        ends_on=date(2026, 1, 20),
    )

    report = absence_kind_days.absence_kind_days(database, **WINDOW)

    january = report.months[0]
    assert january.days == 4
    assert january.days_for(AbsenceKind.SICKNESS) == 3
    assert january.worst_kind == "sickness"


def test_an_open_absence_is_counted_to_the_end_of_its_month(
    database: Database, seeded: None
) -> None:
    an_absence(
        database,
        suffix="c",
        kind=AbsenceKind.INJURY,
        starts_on=date(2026, 2, 25),
        ends_on=None,
    )

    report = absence_kind_days.absence_kind_days(database, **WINDOW)

    assert report.months[1].days == 4
    assert report.months[1].worst_kind == "injury"
    assert report.months[0].worst_kind is None


def test_a_backwards_window_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        absence_kind_days.absence_kind_days(database, start=date(2026, 3, 1), end=date(2026, 2, 1))


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(
        capsys, "report", "absence-kind-days", "--from", "2026-01-01", "--to", "2026-02-28"
    )

    assert [row["month"] for row in rows] == ["2026-01", "2026-02"]


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys, "report", "absence-kind-days", "--from", "2026-01-01", "--to", "2026-02-28", "--csv"
    )

    assert status == 0
    assert out.splitlines()[0] == "month,kind,days"
