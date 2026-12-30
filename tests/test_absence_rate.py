"""How much of a carer's own working time they were away for.

The rate is days lost against the days the rota asked of them, so a part-timer and a
full-timer with the same days off read differently, and a carer with nothing rostered has
no rate at all.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import absence_rate
from rotessa.errors import InputError
from rotessa.specs.enums import AbsenceKind
from rotessa.store import absences as absence_store
from rotessa.store.database import Database
from rotessa.store.records import Absence
from tests.cli_harness import json_ok, run, seed
from tests.factories import CARER_ID, a_visit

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


def test_the_rate_is_the_days_lost_against_the_days_rostered(
    database: Database, seeded: None
) -> None:
    for offset in range(4):
        a_visit(database, CLOCK.now(), day_on=date(2026, 3, 2) + timedelta(days=offset))
    an_absence(database, starts_on=date(2026, 3, 9), ends_on=date(2026, 3, 9))

    report = absence_rate.absence_rate(database, start=date(2026, 3, 1), end=date(2026, 3, 31))

    row = report.carers[0]
    assert (row.rostered_days, row.lost_days) == (4, 1)
    assert row.rate_bp == 2_000
    assert report.lost_days == 1


def test_a_carer_with_nothing_rostered_has_no_rate(database: Database, seeded: None) -> None:
    report = absence_rate.absence_rate(database, start=date(2026, 3, 1), end=date(2026, 3, 31))

    assert report.carers[0].rate_bp is None


def test_the_highest_rate_reads_first(database: Database, seeded: None) -> None:
    an_absence(database, starts_on=date(2026, 3, 2), ends_on=date(2026, 3, 4))
    a_visit(database, CLOCK.now(), day_on=date(2026, 3, 5))

    report = absence_rate.absence_rate(database, start=date(2026, 3, 1), end=date(2026, 3, 31))

    assert report.carers[0].rate_bp == 7_500


def test_a_backwards_window_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        absence_rate.absence_rate(database, start=date(2026, 4, 1), end=date(2026, 3, 1))


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(capsys, "report", "absence-rate", "--from", "2026-03-01", "--to", "2026-03-31")

    assert [(row["carer"], row["rate_bp"]) for row in rows] == [("CAR-0001", None)]


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys, "report", "absence-rate", "--from", "2026-03-01", "--to", "2026-03-31", "--csv"
    )

    assert status == 0
    assert out.splitlines()[0] == "carer,name,rostered_days,lost_days,rate_bp"
    assert out.splitlines()[1] == "CAR-0001,Nadia Haddad,0,0,"
