"""How much of the team's absence one carer accounts for.

The days are the days of the window each absence covered, and the share is of the team's own
total rather than of the calendar.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import absence_share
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


def test_the_share_is_of_the_team_total(database: Database, seeded: None) -> None:
    an_absence(database, starts_on=date(2026, 3, 2), ends_on=date(2026, 3, 3))

    report = absence_share.absence_share(database, start=date(2026, 3, 1), end=date(2026, 3, 31))

    row = report.carers[0]
    assert (row.carer_reference, row.days) == ("CAR-001", 2)
    assert report.share_bp(row) == 10_000
    assert report.days == 2


def test_no_absence_reads_as_no_rows(database: Database, seeded: None) -> None:
    report = absence_share.absence_share(database, start=date(2026, 3, 1), end=date(2026, 3, 31))

    assert report.carers == ()
    assert report.days == 0


def test_a_backwards_window_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        absence_share.absence_share(database, start=date(2026, 4, 1), end=date(2026, 3, 1))


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(capsys, "report", "absence-share", "--from", "2026-03-01", "--to", "2026-03-31")

    assert rows == []


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys, "report", "absence-share", "--from", "2026-03-01", "--to", "2026-03-31", "--csv"
    )

    assert status == 0
    assert out.splitlines() == ["carer,name,days,share_bp"]
