"""How long each carer waited between supervisions.

Gaps are measured between two supervisions of the same carer, read against the window.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import supervision_carer_gap
from rotessa.errors import InputError
from rotessa.specs.enums import SupervisionKind
from rotessa.store import supervisions as supervision_store
from rotessa.store.database import Database
from rotessa.store.records import Supervision
from tests.cli_harness import json_ok, run, seed
from tests.factories import CARER_ID, Window

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))

WINDOW: Window = {"start": date(2026, 1, 1), "end": date(2026, 2, 28)}


def a_supervision(database: Database, *, suffix: str, held_on: date) -> None:
    """One supervision for the seeded carer."""
    supervision_store.insert(
        database,
        Supervision(
            id=f"sup_{suffix}",
            carer_id=CARER_ID,
            kind=SupervisionKind.ONE_TO_ONE,
            held_on=held_on,
            supervisor="manager",
            notes="",
            next_due_on=date(2026, 6, 1),
            created_at=CLOCK.now(),
            created_by="manager",
        ),
    )


def test_the_wait_between_two_supervisions_is_named_per_carer(
    database: Database, seeded: None
) -> None:
    a_supervision(database, suffix="a", held_on=date(2026, 1, 5))
    a_supervision(database, suffix="b", held_on=date(2026, 2, 4))

    report = supervision_carer_gap.supervision_carer_gap(database, **WINDOW)

    assert report.carers == 1
    assert report.rows[0].held == 2
    assert report.rows[0].mean_gap == 30.0
    assert report.longest_gap == 30


def test_a_carer_seen_once_has_no_wait(database: Database, seeded: None) -> None:
    a_supervision(database, suffix="c", held_on=date(2026, 1, 9))

    report = supervision_carer_gap.supervision_carer_gap(database, **WINDOW)

    assert report.rows[0].gaps == 0
    assert report.rows[0].mean_gap is None


def test_a_backwards_window_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        supervision_carer_gap.supervision_carer_gap(
            database, start=date(2026, 3, 1), end=date(2026, 2, 1)
        )


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(
        capsys, "report", "supervision-carer-gap", "--from", "2026-01-01", "--to", "2026-02-28"
    )

    assert rows == []


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys,
        "report",
        "supervision-carer-gap",
        "--from",
        "2026-01-01",
        "--to",
        "2026-02-28",
        "--csv",
    )

    assert status == 0
    assert out.splitlines()[0] == ("carer_reference,held,gaps,mean_gap_days,longest_gap_days")
