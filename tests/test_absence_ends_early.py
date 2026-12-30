"""Absences that end before they start."""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import absence_ends_early
from rotessa.errors import InputError
from rotessa.specs.enums import AbsenceKind
from rotessa.store import absences as absence_store
from rotessa.store.database import Database
from rotessa.store.records import Absence
from tests.cli_harness import json_ok, run, seed
from tests.factories import CARER_ID, Window

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))
WINDOW: Window = {"start": date(2026, 1, 1), "end": date(2026, 1, 31)}


def an_absence(
    database: Database, *, absence_id: str, starts_on: date, ends_on: date | None
) -> None:
    """One spell off, dated as given."""
    absence_store.insert(
        database,
        Absence(
            id=absence_id,
            carer_id=CARER_ID,
            kind=AbsenceKind.SICKNESS,
            starts_on=starts_on,
            ends_on=ends_on,
            reason="flu",
            return_to_work_on=None,
            interviewed_by="",
            interview_notes="",
            created_at=CLOCK.now(),
            created_by="office",
        ),
    )


def test_an_absence_ending_before_it_starts_is_listed(database: Database, seeded: None) -> None:
    an_absence(database, absence_id="abs_1", starts_on=date(2026, 1, 12), ends_on=date(2026, 1, 9))

    report = absence_ends_early.absence_ends_early(database, **WINDOW)

    assert [row.absence_id for row in report.rows] == ["abs_1"]
    assert report.rows[0].days_backwards == 3


def test_a_normal_absence_is_left_out(database: Database, seeded: None) -> None:
    an_absence(database, absence_id="abs_2", starts_on=date(2026, 1, 5), ends_on=date(2026, 1, 9))

    assert absence_ends_early.absence_ends_early(database, **WINDOW).rows == ()


def test_an_open_absence_is_not_read(database: Database, seeded: None) -> None:
    an_absence(database, absence_id="abs_3", starts_on=date(2026, 1, 5), ends_on=None)

    assert absence_ends_early.absence_ends_early(database, **WINDOW).rows == ()


def test_a_backwards_window_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        absence_ends_early.absence_ends_early(
            database, start=date(2026, 2, 1), end=date(2026, 1, 1)
        )


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(
        capsys, "report", "absence-ends-early", "--from", "2026-01-01", "--to", "2026-01-31"
    )

    assert rows == []


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys,
        "report",
        "absence-ends-early",
        "--from",
        "2026-01-01",
        "--to",
        "2026-01-31",
        "--csv",
    )

    assert status == 0
    assert out.splitlines()[0] == (
        "absence_id,carer_reference,kind,starts_on,ends_on,days_backwards"
    )
