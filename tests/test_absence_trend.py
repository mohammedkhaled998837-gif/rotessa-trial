"""How much of each month the team was away.

A spell is counted in the month it started, and the days are counted where they fell, so a
stretch across the end of a month puts its days in both.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import absence_trend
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


def test_a_stretch_across_a_month_end_splits_its_days(database: Database, seeded: None) -> None:
    an_absence(database, starts_on=date(2026, 2, 27), ends_on=date(2026, 3, 2))

    trend = absence_trend.absence_trend(database, start=date(2026, 2, 1), end=date(2026, 3, 31))

    counted = {month.month_start.isoformat()[:7]: month for month in trend.months}
    assert counted["2026-02"].days == 2
    assert counted["2026-03"].days == 2
    assert counted["2026-02"].spells == 1
    assert counted["2026-03"].spells == 0


def test_a_quiet_month_keeps_its_row(database: Database, seeded: None) -> None:
    trend = absence_trend.absence_trend(database, start=date(2026, 1, 1), end=date(2026, 3, 31))

    assert [month.month_start.isoformat()[:7] for month in trend.months] == [
        "2026-01",
        "2026-02",
        "2026-03",
    ]
    assert trend.days == 0


def test_the_carers_touched_are_counted_once(database: Database, seeded: None) -> None:
    an_absence(database, starts_on=date(2026, 3, 2), ends_on=date(2026, 3, 3))
    an_absence(database, starts_on=date(2026, 3, 10), ends_on=date(2026, 3, 11))

    trend = absence_trend.absence_trend(database, start=date(2026, 3, 1), end=date(2026, 3, 31))

    assert trend.months[0].spells == 2
    assert trend.months[0].carers == 1


def test_a_backwards_window_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        absence_trend.absence_trend(database, start=date(2026, 4, 1), end=date(2026, 3, 1))


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(capsys, "report", "absence-trend", "--from", "2026-03-01", "--to", "2026-03-31")

    assert rows == [{"month": "2026-03", "spells": 0, "days": 0, "carers": 0}]


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys, "report", "absence-trend", "--from", "2026-03-01", "--to", "2026-03-31", "--csv"
    )

    assert status == 0
    assert out.splitlines()[0] == "month,spells,days,carers"
    assert out.splitlines()[1] == "2026-03,0,0,0"
