"""How far apart a carer's supervision conversations actually fall.

The interval is the average of the gaps between one conversation and the next inside the
window, so a carer with a single conversation has no interval to give.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import supervision_interval
from rotessa.errors import InputError
from rotessa.specs.enums import SupervisionKind
from rotessa.store import supervisions as supervision_store
from rotessa.store.database import Database
from rotessa.store.records import Supervision
from tests.cli_harness import json_ok, run, seed
from tests.factories import CARER_ID

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))


def a_conversation(database: Database, *, held_on: date, key: str) -> None:
    """One supervision conversation for the seeded carer."""
    supervision_store.insert(
        database,
        Supervision(
            id=f"sup_{key}",
            carer_id=CARER_ID,
            kind=SupervisionKind.ONE_TO_ONE,
            held_on=held_on,
            supervisor="Dana",
            notes="",
            next_due_on=held_on,
            created_at=CLOCK.now(),
            created_by="manager",
        ),
    )


def test_the_interval_is_the_gap_between_conversations(database: Database, seeded: None) -> None:
    a_conversation(database, held_on=date(2026, 3, 2), key="a")
    a_conversation(database, held_on=date(2026, 3, 30), key="b")

    report = supervision_interval.supervision_interval(
        database, start=date(2026, 3, 1), end=date(2026, 3, 31)
    )

    row = report.carers[0]
    assert row.conversations == 2
    assert row.average_gap_days == 28
    assert row.last_held_on == date(2026, 3, 30)


def test_one_conversation_has_no_interval(database: Database, seeded: None) -> None:
    a_conversation(database, held_on=date(2026, 3, 2), key="a")

    report = supervision_interval.supervision_interval(
        database, start=date(2026, 3, 1), end=date(2026, 3, 31)
    )

    assert report.carers[0].average_gap_days is None
    assert report.carers[0].conversations == 1


def test_a_carer_with_none_is_shown_with_a_dash(database: Database, seeded: None) -> None:
    report = supervision_interval.supervision_interval(
        database, start=date(2026, 3, 1), end=date(2026, 3, 31)
    )

    assert report.carers[0].conversations == 0
    assert report.carers[0].last_held_on is None


def test_a_backwards_window_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        supervision_interval.supervision_interval(
            database, start=date(2026, 4, 1), end=date(2026, 3, 1)
        )


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(
        capsys, "report", "supervision-interval", "--from", "2026-03-01", "--to", "2026-03-31"
    )

    assert [(row["carer"], row["conversations"], row["average_gap_days"]) for row in rows] == [
        ("CAR-0001", 0, None)
    ]


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys,
        "report",
        "supervision-interval",
        "--from",
        "2026-03-01",
        "--to",
        "2026-03-31",
        "--csv",
    )

    assert status == 0
    assert out.splitlines()[0] == "carer,name,conversations,average_gap_days,last_held"
    assert out.splitlines()[1] == "CAR-0001,Nadia Haddad,0,,"
