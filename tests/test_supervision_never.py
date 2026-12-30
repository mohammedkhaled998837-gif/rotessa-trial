"""Which active carers have no supervision on record at all.

A carer is counted when they are active on the books and no supervision in the lookback names them.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import supervision_never
from rotessa.specs.enums import SupervisionKind
from rotessa.store import supervisions as supervision_store
from rotessa.store.database import Database
from rotessa.store.records import Supervision
from tests.cli_harness import json_ok, run, seed
from tests.factories import CARER_ID

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))


def a_supervision(database: Database, *, held_on: date) -> None:
    """One supervision for the seeded carer."""
    supervision_store.insert(
        database,
        Supervision(
            id="sup_seen",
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


def test_a_carer_with_no_supervision_is_counted(database: Database, seeded: None) -> None:
    report = supervision_never.supervision_never(database, as_of=date(2026, 3, 1))

    assert report.carers_on_books == 1
    assert report.carers == 1
    assert report.share == 1.0


def test_a_carer_seen_inside_the_lookback_is_not_counted(database: Database, seeded: None) -> None:
    a_supervision(database, held_on=date(2026, 1, 15))

    report = supervision_never.supervision_never(database, as_of=date(2026, 3, 1))

    assert report.rows == ()
    assert report.share == 0.0


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(capsys, "report", "supervision-never", "--as-of", "2026-03-01")

    assert [row["carer_reference"] for row in rows]


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(capsys, "report", "supervision-never", "--as-of", "2026-03-01", "--csv")

    assert status == 0
    assert out.splitlines()[0] == "carer_reference"
