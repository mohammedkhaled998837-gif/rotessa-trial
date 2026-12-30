"""Which carers are past their next supervision, and by how many days.

Each carer is read against the day their latest supervision said the next one was due.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import supervision_overdue
from rotessa.specs.enums import SupervisionKind
from rotessa.store import supervisions as supervision_store
from rotessa.store.database import Database
from rotessa.store.records import Supervision
from tests.cli_harness import json_ok, run, seed
from tests.factories import CARER_ID

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))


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


def test_the_latest_supervision_sets_the_next_day(database: Database, seeded: None) -> None:
    a_supervision(database, suffix="a", held_on=date(2025, 10, 1), next_due_on=date(2025, 12, 1))
    a_supervision(database, suffix="b", held_on=date(2025, 12, 20), next_due_on=date(2026, 2, 20))

    report = supervision_overdue.supervision_overdue(database, as_of=date(2026, 3, 1))

    assert report.carers == 1
    row = report.rows[0]
    assert row.last_held_on == date(2025, 12, 20)
    assert row.overdue_days == 9
    assert report.longest_days == 9


def test_a_carer_seen_since_is_not_counted(database: Database, seeded: None) -> None:
    a_supervision(database, suffix="c", held_on=date(2026, 2, 1), next_due_on=date(2026, 4, 1))

    report = supervision_overdue.supervision_overdue(database, as_of=date(2026, 3, 1))

    assert report.rows == ()
    assert report.longest_days == 0


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(capsys, "report", "supervision-overdue", "--as-of", "2026-03-01")

    assert rows == []


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(capsys, "report", "supervision-overdue", "--as-of", "2026-03-01", "--csv")

    assert status == 0
    assert out.splitlines()[0] == "carer_reference,last_held_on,next_due_on,overdue_days"
