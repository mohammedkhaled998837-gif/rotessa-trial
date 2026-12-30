"""Supervision conversations with nobody named as the supervisor."""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import supervision_no_supervisor
from rotessa.errors import InputError
from rotessa.specs.enums import SupervisionKind
from rotessa.store import supervisions as supervision_store
from rotessa.store.database import Database
from rotessa.store.records import Supervision
from tests.cli_harness import json_ok, run, seed
from tests.factories import CARER_ID, Window

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))
WINDOW: Window = {"start": date(2026, 1, 1), "end": date(2026, 1, 31)}


def a_session(database: Database, *, supervision_id: str, supervisor: str) -> None:
    """One supervision conversation, held or not by somebody named."""
    supervision_store.insert(
        database,
        Supervision(
            id=supervision_id,
            carer_id=CARER_ID,
            kind=SupervisionKind.ONE_TO_ONE,
            held_on=date(2026, 1, 14),
            supervisor=supervisor,
            notes="went through the fortnight's visits",
            next_due_on=date(2026, 3, 14),
            created_at=CLOCK.now(),
            created_by="office",
        ),
    )


def test_a_session_with_no_supervisor_is_listed(database: Database, seeded: None) -> None:
    a_session(database, supervision_id="sup_1", supervisor="  ")

    report = supervision_no_supervisor.supervision_no_supervisor(database, **WINDOW)

    assert [row.supervision_id for row in report.rows] == ["sup_1"]
    assert report.rows[0].carer_reference == "CAR-001"
    assert report.held == 1


def test_a_session_with_a_supervisor_is_left_out(database: Database, seeded: None) -> None:
    a_session(database, supervision_id="sup_2", supervisor="Ruth Adeyemi")

    report = supervision_no_supervisor.supervision_no_supervisor(database, **WINDOW)

    assert report.rows == ()
    assert report.held == 1


def test_a_backwards_window_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        supervision_no_supervisor.supervision_no_supervisor(
            database, start=date(2026, 2, 1), end=date(2026, 1, 1)
        )


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(
        capsys,
        "report",
        "supervision-no-supervisor",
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
        "supervision-no-supervisor",
        "--from",
        "2026-01-01",
        "--to",
        "2026-01-31",
        "--csv",
    )

    assert status == 0
    assert out.splitlines()[0] == ("supervision_id,carer_reference,held_on,kind,next_due_on")
