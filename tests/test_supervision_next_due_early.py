"""Supervisions whose next session is due before the one recorded."""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import supervision_next_due_early
from rotessa.errors import InputError
from rotessa.specs.enums import SupervisionKind
from rotessa.store import supervisions as supervision_store
from rotessa.store.database import Database
from rotessa.store.records import Supervision
from tests.cli_harness import json_ok, run, seed
from tests.factories import CARER_ID, Window

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))
WINDOW: Window = {"start": date(2026, 1, 1), "end": date(2026, 1, 31)}


def a_supervision(
    database: Database, *, supervision_id: str, held_on: date, next_due_on: date
) -> None:
    """One session with whatever next date it was given."""
    supervision_store.insert(
        database,
        Supervision(
            id=supervision_id,
            carer_id=CARER_ID,
            kind=SupervisionKind.ONE_TO_ONE,
            held_on=held_on,
            supervisor="Ruth Adeyemi",
            notes="went through the month",
            next_due_on=next_due_on,
            created_at=CLOCK.now(),
            created_by="office",
        ),
    )


def test_a_next_date_before_the_session_is_listed(database: Database, seeded: None) -> None:
    a_supervision(
        database,
        supervision_id="sup_1",
        held_on=date(2026, 1, 14),
        next_due_on=date(2026, 1, 7),
    )

    report = supervision_next_due_early.supervision_next_due_early(database, **WINDOW)

    assert [row.supervision_id for row in report.rows] == ["sup_1"]
    assert report.rows[0].days_backwards == 7


def test_a_next_date_after_the_session_is_left_out(database: Database, seeded: None) -> None:
    a_supervision(
        database,
        supervision_id="sup_2",
        held_on=date(2026, 1, 14),
        next_due_on=date(2026, 3, 14),
    )

    assert supervision_next_due_early.supervision_next_due_early(database, **WINDOW).rows == ()


def test_a_backwards_window_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        supervision_next_due_early.supervision_next_due_early(
            database, start=date(2026, 2, 1), end=date(2026, 1, 1)
        )


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(
        capsys,
        "report",
        "supervision-next-due-early",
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
        "supervision-next-due-early",
        "--from",
        "2026-01-01",
        "--to",
        "2026-01-31",
        "--csv",
    )

    assert status == 0
    assert out.splitlines()[0] == (
        "supervision_id,carer_reference,kind,held_on,next_due_on,days_backwards"
    )
