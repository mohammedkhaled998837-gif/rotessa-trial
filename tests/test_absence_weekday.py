"""Which days of the week a team is away on.

A day is counted on the weekday it fell on, so a stretch across a weekend puts its days on
the weekend, and the weekdays nobody was away keep their rows.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import absence_weekday
from rotessa.errors import InputError
from rotessa.specs.enums import AbsenceKind
from rotessa.store import absences as absence_store
from rotessa.store.database import Database
from rotessa.store.records import Absence
from tests.cli_harness import json_ok, run, seed
from tests.factories import CARER_ID

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))


def an_absence(database: Database, *, starts_on: date, ends_on: date | None) -> None:
    """A stretch of sickness on the carer's record."""
    absence_store.insert(
        database,
        Absence(
            id=f"abs_{starts_on.isoformat()}",
            carer_id=CARER_ID,
            kind=AbsenceKind.SICKNESS,
            starts_on=starts_on,
            ends_on=ends_on,
            reason="flu",
            return_to_work_on=None,
            interviewed_by="",
            interview_notes="",
            created_at=CLOCK.now(),
            created_by="manager",
        ),
    )


def test_a_day_is_counted_on_its_weekday(database: Database, seeded: None) -> None:
    an_absence(database, starts_on=date(2026, 3, 2), ends_on=date(2026, 3, 3))

    pattern = absence_weekday.absence_by_weekday(
        database, start=date(2026, 3, 1), end=date(2026, 3, 31)
    )

    counted = {row.weekday: (row.spells, row.days) for row in pattern.weekdays}
    assert counted["Monday"] == (1, 1)
    assert counted["Tuesday"] == (0, 1)
    assert counted["Wednesday"] == (0, 0)


def test_a_stretch_across_a_weekend_lands_on_the_weekend(database: Database, seeded: None) -> None:
    an_absence(database, starts_on=date(2026, 3, 6), ends_on=date(2026, 3, 9))

    pattern = absence_weekday.absence_by_weekday(
        database, start=date(2026, 3, 1), end=date(2026, 3, 31)
    )

    counted = {row.weekday: row.days for row in pattern.weekdays}
    assert counted["Saturday"] == 1
    assert counted["Sunday"] == 1
    assert counted["Friday"] == 1
    assert pattern.days == 4


def test_an_open_absence_is_counted_to_the_end_of_the_window(
    database: Database, seeded: None
) -> None:
    an_absence(database, starts_on=date(2026, 3, 9), ends_on=None)

    pattern = absence_weekday.absence_by_weekday(
        database, start=date(2026, 3, 9), end=date(2026, 3, 15)
    )

    assert pattern.days == 7


def test_every_weekday_keeps_its_row(database: Database, seeded: None) -> None:
    pattern = absence_weekday.absence_by_weekday(
        database, start=date(2026, 3, 1), end=date(2026, 3, 31)
    )

    assert [row.weekday for row in pattern.weekdays] == [
        "Monday",
        "Tuesday",
        "Wednesday",
        "Thursday",
        "Friday",
        "Saturday",
        "Sunday",
    ]
    assert len(pattern.weekdays) == 7
    assert pattern.days == 0


def test_a_backwards_window_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        absence_weekday.absence_by_weekday(database, start=date(2026, 4, 1), end=date(2026, 3, 1))


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(
        capsys, "report", "absence-weekday", "--from", "2026-03-01", "--to", "2026-03-31"
    )

    assert [row["weekday"] for row in rows] == [
        "Monday",
        "Tuesday",
        "Wednesday",
        "Thursday",
        "Friday",
        "Saturday",
        "Sunday",
    ]
    assert len(rows) == 7


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys, "report", "absence-weekday", "--from", "2026-03-01", "--to", "2026-03-31", "--csv"
    )

    assert status == 0
    assert out.splitlines()[0] == "weekday,spells,days"
    assert out.splitlines()[1] == "Monday,0,0"
