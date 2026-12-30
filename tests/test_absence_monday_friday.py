"""Absences that bracket the weekend."""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import absence_monday_friday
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
    """One spell off, from a Monday or otherwise."""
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


def test_a_monday_to_friday_absence_is_listed(database: Database, seeded: None) -> None:
    an_absence(
        database,
        absence_id="abs_mf",
        starts_on=date(2026, 1, 5),
        ends_on=date(2026, 1, 9),
    )

    report = absence_monday_friday.absence_monday_friday(database, **WINDOW)

    assert [row.carer_reference for row in report.rows] == ["CAR-001"]
    assert report.rows[0].starts_week is True
    assert report.rows[0].ends_week is True
    assert report.both == 1


def test_an_absence_ending_on_a_friday_is_listed(database: Database, seeded: None) -> None:
    an_absence(
        database,
        absence_id="abs_fri",
        starts_on=date(2026, 1, 7),
        ends_on=date(2026, 1, 9),
    )

    report = absence_monday_friday.absence_monday_friday(database, **WINDOW)

    assert report.bracketed == 1
    assert report.rows[0].ends_week is True
    assert report.rows[0].starts_week is False


def test_a_midweek_absence_is_left_out(database: Database, seeded: None) -> None:
    an_absence(
        database,
        absence_id="abs_mid",
        starts_on=date(2026, 1, 6),
        ends_on=date(2026, 1, 8),
    )

    report = absence_monday_friday.absence_monday_friday(database, **WINDOW)

    assert report.rows == ()
    assert report.absences == 1


def test_a_backwards_window_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        absence_monday_friday.absence_monday_friday(
            database, start=date(2026, 2, 1), end=date(2026, 1, 1)
        )


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(
        capsys, "report", "absence-monday-friday", "--from", "2026-01-01", "--to", "2026-01-31"
    )

    assert rows == []


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys,
        "report",
        "absence-monday-friday",
        "--from",
        "2026-01-01",
        "--to",
        "2026-01-31",
        "--csv",
    )

    assert status == 0
    assert out.splitlines()[0] == ("carer_reference,kind,starts_on,ends_on,starts_week,ends_week")
