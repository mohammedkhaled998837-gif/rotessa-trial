"""How long each carer went between supervisions, month by month.

A gap is measured between two supervisions of the same carer and read against the month of the later
one, so a long silence shows up in the month it ended.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import supervision_gap
from rotessa.errors import InputError
from rotessa.specs.enums import SupervisionKind
from rotessa.store import supervisions as supervision_store
from rotessa.store.database import Database
from rotessa.store.records import Supervision
from tests.cli_harness import json_ok, run, seed
from tests.factories import CARER_ID, Window

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))

WINDOW: Window = {"start": date(2026, 1, 1), "end": date(2026, 2, 28)}


def a_supervision(database: Database, *, suffix: str, held_on: date, next_due_on: date) -> None:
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
            next_due_on=next_due_on,
            created_at=CLOCK.now(),
            created_by="manager",
        ),
    )


def test_a_gap_is_read_against_the_month_of_the_later_supervision(
    database: Database, seeded: None
) -> None:
    a_supervision(database, suffix="a", held_on=date(2025, 12, 1), next_due_on=date(2026, 1, 1))
    a_supervision(database, suffix="b", held_on=date(2026, 1, 15), next_due_on=date(2026, 2, 15))

    report = supervision_gap.supervision_gap(database, **WINDOW)

    january = report.months[0]
    assert january.supervisions == 1
    assert january.gaps == 1
    assert january.mean_gap == 45.0
    assert report.longest_gap == 45


def test_a_carer_past_their_next_supervision_is_counted_overdue(
    database: Database, seeded: None
) -> None:
    a_supervision(database, suffix="c", held_on=date(2026, 1, 6), next_due_on=date(2026, 2, 6))

    report = supervision_gap.supervision_gap(database, **WINDOW)

    assert report.overdue == 1
    assert report.months[0].mean_gap is None


def test_a_backwards_window_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        supervision_gap.supervision_gap(database, start=date(2026, 3, 1), end=date(2026, 2, 1))


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(
        capsys, "report", "supervision-gap", "--from", "2026-01-01", "--to", "2026-02-28"
    )

    assert [row["month"] for row in rows] == ["2026-01", "2026-02"]


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys, "report", "supervision-gap", "--from", "2026-01-01", "--to", "2026-02-28", "--csv"
    )

    assert status == 0
    assert out.splitlines()[0] == ("month,supervisions,carers,gaps,mean_gap_days,longest_gap_days")
