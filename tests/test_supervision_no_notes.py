"""Supervisions recorded with nothing written down."""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import supervision_no_notes
from rotessa.errors import InputError
from rotessa.specs.enums import SupervisionKind
from rotessa.store import supervisions as supervision_store
from rotessa.store.database import Database
from tests.cli_harness import json_ok, run, seed
from tests.factories import CARER_ID, Window

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))
WINDOW: Window = {"start": date(2026, 1, 1), "end": date(2026, 1, 31)}


def a_supervision(database: Database, *, notes: str) -> None:
    """One supervision for the seeded carer."""
    supervision_store.insert(
        database,
        supervision_store.to_record(
            {
                "id": "sup_one",
                "carer_id": CARER_ID,
                "kind": str(SupervisionKind.ONE_TO_ONE),
                "held_on": "2026-01-10",
                "supervisor": "manager",
                "notes": notes,
                "next_due_on": "2026-04-10",
                "created_at": CLOCK.now().isoformat(),
                "created_by": "manager",
            }
        ),
    )


def test_a_supervision_with_no_notes_is_listed(database: Database, seeded: None) -> None:
    a_supervision(database, notes="")

    report = supervision_no_notes.supervision_no_notes(database, **WINDOW)

    assert report.supervisions == 1
    assert report.rows[0].carer_reference == "CAR-001"
    assert report.rows[0].held_on == date(2026, 1, 10)


def test_a_supervision_with_notes_is_left_out(database: Database, seeded: None) -> None:
    a_supervision(database, notes="talked about the Tuesday round")

    assert supervision_no_notes.supervision_no_notes(database, **WINDOW).rows == ()


def test_a_backwards_window_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        supervision_no_notes.supervision_no_notes(
            database, start=date(2026, 2, 1), end=date(2026, 1, 1)
        )


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(
        capsys,
        "report",
        "supervision-no-notes",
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
        "supervision-no-notes",
        "--from",
        "2026-01-01",
        "--to",
        "2026-01-31",
        "--csv",
    )

    assert status == 0
    assert out.splitlines()[0] == "carer_reference,carer_name,kind,held_on,supervisor"
