"""Supervisions recorded for carers who have left."""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import supervision_after_carer_left
from rotessa.errors import InputError
from rotessa.specs.enums import CarerStatus, SupervisionKind
from rotessa.store import carers as carer_store
from rotessa.store import supervisions as supervision_store
from rotessa.store.database import Database
from rotessa.store.records import Supervision
from tests.cli_harness import json_ok, run, seed
from tests.factories import CARER_ID, Window

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))
WINDOW: Window = {"start": date(2026, 1, 1), "end": date(2026, 1, 31)}


def a_supervision(database: Database, *, supervision_id: str) -> None:
    """One supervision for the seeded carer."""
    supervision_store.insert(
        database,
        Supervision(
            id=supervision_id,
            carer_id=CARER_ID,
            kind=SupervisionKind.ONE_TO_ONE,
            held_on=date(2026, 1, 14),
            supervisor="Ruth Adeyemi",
            notes="last week on the rota",
            next_due_on=date(2026, 3, 14),
            created_at=CLOCK.now(),
            created_by="office",
        ),
    )


def test_a_supervision_for_a_carer_who_left_is_listed(database: Database, seeded: None) -> None:
    carer_store.update(database, CARER_ID, {"status": str(CarerStatus.INACTIVE)})
    a_supervision(database, supervision_id="sup_left")

    report = supervision_after_carer_left.supervision_after_carer_left(database, **WINDOW)

    assert [row.supervision_id for row in report.rows] == ["sup_left"]
    assert report.rows[0].carer_status == "inactive"
    assert report.held == 1


def test_a_supervision_for_an_active_carer_is_left_out(database: Database, seeded: None) -> None:
    a_supervision(database, supervision_id="sup_live")

    report = supervision_after_carer_left.supervision_after_carer_left(database, **WINDOW)

    assert report.rows == ()
    assert report.held == 1


def test_a_backwards_window_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        supervision_after_carer_left.supervision_after_carer_left(
            database, start=date(2026, 2, 1), end=date(2026, 1, 1)
        )


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(
        capsys,
        "report",
        "supervision-after-carer-left",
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
        "supervision-after-carer-left",
        "--from",
        "2026-01-01",
        "--to",
        "2026-01-31",
        "--csv",
    )

    assert status == 0
    assert out.splitlines()[0] == (
        "supervision_id,carer_reference,carer_status,held_on,kind,supervisor"
    )
