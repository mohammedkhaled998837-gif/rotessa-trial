"""Carers supervised twice on one day."""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import supervision_same_day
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
    database: Database,
    *,
    supervision_id: str,
    held_on: date,
    kind: SupervisionKind = SupervisionKind.ONE_TO_ONE,
) -> None:
    """One supervision for the seeded carer."""
    supervision_store.insert(
        database,
        Supervision(
            id=supervision_id,
            carer_id=CARER_ID,
            kind=kind,
            held_on=held_on,
            supervisor="Ruth Adeyemi",
            notes="went through the month",
            next_due_on=date(2026, 3, 14),
            created_at=CLOCK.now(),
            created_by="office",
        ),
    )


def test_two_sessions_on_one_day_are_listed(database: Database, seeded: None) -> None:
    a_supervision(database, supervision_id="sup_1", held_on=date(2026, 1, 14))
    a_supervision(
        database,
        supervision_id="sup_2",
        held_on=date(2026, 1, 14),
        kind=SupervisionKind.SPOT_CHECK,
    )

    report = supervision_same_day.supervision_same_day(database, **WINDOW)

    assert report.days == 1
    assert report.rows[0].sessions == 2
    assert report.extra_sessions == 1


def test_sessions_on_different_days_are_left_out(database: Database, seeded: None) -> None:
    a_supervision(database, supervision_id="sup_3", held_on=date(2026, 1, 14))
    a_supervision(database, supervision_id="sup_4", held_on=date(2026, 1, 20))

    assert supervision_same_day.supervision_same_day(database, **WINDOW).rows == ()


def test_a_backwards_window_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        supervision_same_day.supervision_same_day(
            database, start=date(2026, 2, 1), end=date(2026, 1, 1)
        )


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(
        capsys, "report", "supervision-same-day", "--from", "2026-01-01", "--to", "2026-01-31"
    )

    assert rows == []


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys,
        "report",
        "supervision-same-day",
        "--from",
        "2026-01-01",
        "--to",
        "2026-01-31",
        "--csv",
    )

    assert status == 0
    assert out.splitlines()[0] == "carer_reference,held_on,sessions,kinds,supervisors"
