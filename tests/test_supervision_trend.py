"""How many supervision conversations happened a month.

A review asks whether the agency is keeping up, so the tests pin the month a conversation is
counted in, the carers it covered, and the quiet month that keeps its row.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import supervision as supervision_service
from rotessa.domain import supervision_trend
from rotessa.errors import InputError
from rotessa.specs.enums import SupervisionKind
from rotessa.store.database import Database
from tests.cli_harness import json_ok, run, seed
from tests.factories import CARER_ID

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))


def a_conversation(database: Database, *, held_on: date) -> None:
    """One supervision conversation, held on a day."""
    supervision_service.record(
        database,
        CLOCK,
        carer_id=CARER_ID,
        kind=SupervisionKind.ONE_TO_ONE,
        held_on=held_on,
        supervisor="manager",
        actor="manager",
    )


def test_a_conversation_is_counted_in_its_month(database: Database, seeded: None) -> None:
    a_conversation(database, held_on=date(2026, 2, 10))

    rows = supervision_trend.supervision_trend(
        database, start=date(2026, 1, 1), end=date(2026, 3, 31)
    )

    assert [(row.month_start.isoformat()[:7], row.conversations, row.carers) for row in rows] == [
        ("2026-01", 0, 0),
        ("2026-02", 1, 1),
        ("2026-03", 0, 0),
    ]


def test_a_quiet_month_keeps_its_row(database: Database, seeded: None) -> None:
    rows = supervision_trend.supervision_trend(
        database, start=date(2026, 1, 1), end=date(2026, 4, 30)
    )

    assert len(rows) == 4
    assert all(row.conversations == 0 for row in rows)


def test_a_backwards_window_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        supervision_trend.supervision_trend(database, start=date(2026, 4, 1), end=date(2026, 3, 1))


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(
        capsys, "report", "supervision-trend", "--from", "2026-01-01", "--to", "2026-02-28"
    )

    assert [row["month"] for row in rows] == ["2026-01", "2026-02"]


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys, "report", "supervision-trend", "--from", "2026-01-01", "--to", "2026-02-28", "--csv"
    )

    assert status == 0
    assert out.splitlines()[0] == "month,conversations,carers"
