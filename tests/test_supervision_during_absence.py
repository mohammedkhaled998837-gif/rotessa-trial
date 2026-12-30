"""Supervisions recorded on a day the carer was away."""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import supervision_during_absence
from rotessa.errors import InputError
from rotessa.specs.enums import AbsenceKind, SupervisionKind
from rotessa.store import absences as absence_store
from rotessa.store import supervisions as supervision_store
from rotessa.store.database import Database
from rotessa.store.records import Absence, Supervision
from tests.cli_harness import json_ok, run, seed
from tests.factories import CARER_ID, Window

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))
WINDOW: Window = {"start": date(2026, 1, 1), "end": date(2026, 1, 31)}


def an_absence(database: Database, *, ends_on: date | None = date(2026, 1, 12)) -> None:
    """A spell off for the seeded carer."""
    absence_store.insert(
        database,
        Absence(
            id="abs_1",
            carer_id=CARER_ID,
            kind=AbsenceKind.SICKNESS,
            starts_on=date(2026, 1, 5),
            ends_on=ends_on,
            reason="flu",
            return_to_work_on=None,
            interviewed_by="",
            interview_notes="",
            created_at=CLOCK.now(),
            created_by="office",
        ),
    )


def a_supervision(database: Database, *, supervision_id: str, held_on: date) -> None:
    """One supervision conversation on a day."""
    supervision_store.insert(
        database,
        Supervision(
            id=supervision_id,
            carer_id=CARER_ID,
            kind=SupervisionKind.ONE_TO_ONE,
            held_on=held_on,
            supervisor="Ruth Adeyemi",
            notes="went through the month",
            next_due_on=date(2026, 3, 20),
            created_at=CLOCK.now(),
            created_by="office",
        ),
    )


def test_a_supervision_inside_an_absence_is_listed(database: Database, seeded: None) -> None:
    an_absence(database)
    a_supervision(database, supervision_id="sup_1", held_on=date(2026, 1, 7))

    report = supervision_during_absence.supervision_during_absence(database, **WINDOW)

    assert [row.supervision_id for row in report.rows] == ["sup_1"]
    assert report.rows[0].absence_start == date(2026, 1, 5)
    assert report.rows[0].absence_kind == "sickness"


def test_a_supervision_after_the_absence_is_left_out(database: Database, seeded: None) -> None:
    an_absence(database)
    a_supervision(database, supervision_id="sup_2", held_on=date(2026, 1, 20))

    assert supervision_during_absence.supervision_during_absence(database, **WINDOW).rows == ()


def test_an_open_absence_covers_the_days_after_it_started(database: Database, seeded: None) -> None:
    an_absence(database, ends_on=None)
    a_supervision(database, supervision_id="sup_3", held_on=date(2026, 1, 28))

    report = supervision_during_absence.supervision_during_absence(database, **WINDOW)

    assert [row.supervision_id for row in report.rows] == ["sup_3"]


def test_a_backwards_window_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        supervision_during_absence.supervision_during_absence(
            database, start=date(2026, 2, 1), end=date(2026, 1, 1)
        )


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(
        capsys,
        "report",
        "supervision-during-absence",
        "--from",
        "2026-01-01",
        "--to",
        "2026-01-31",
    )

    assert rows == []


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys,
        "report",
        "supervision-during-absence",
        "--from",
        "2026-01-01",
        "--to",
        "2026-01-31",
        "--csv",
    )

    assert status == 0
    assert out.splitlines()[0] == (
        "supervision_id,carer_reference,held_on,kind,absence_start,absence_end,absence_kind"
    )
