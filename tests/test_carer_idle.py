"""Which active carers had no visit at all in the window.

A carer is idle when they are active on the books and no visit in the window names them.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import carer_idle
from rotessa.errors import InputError
from rotessa.specs.enums import VisitState
from rotessa.store import visits as visit_store
from rotessa.store.database import Database
from rotessa.store.records import Visit
from tests.cli_harness import json_ok, run, seed
from tests.factories import CARER_ID, CLIENT_ID, Window

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))

WINDOW: Window = {"start": date(2026, 1, 1), "end": date(2026, 1, 31)}


def a_visit(database: Database, *, suffix: str, on: date, carer: str | None) -> None:
    """One visit for the seeded client, with a carer booked or not."""
    visit_store.insert(
        database,
        Visit(
            id=f"vis_{suffix}",
            client_id=CLIENT_ID,
            plan_visit_id=None,
            carer_id=carer,
            visit_date=on,
            window_start_minute=540,
            window_end_minute=600,
            duration_minutes=60,
            task="personal care",
            required_skill=None,
            state=VisitState.PLANNED,
            started_at=None,
            completed_at=None,
            minutes_delivered=None,
            outcome_note=None,
            created_at=CLOCK.now(),
            updated_at=CLOCK.now(),
        ),
    )


def test_a_carer_with_no_visit_is_idle(database: Database, seeded: None) -> None:
    report = carer_idle.carer_idle(database, **WINDOW)

    assert report.carers_on_books == 1
    assert report.idle == 1
    assert report.share == 1.0


def test_a_carer_with_a_visit_is_not_idle(database: Database, seeded: None) -> None:
    a_visit(database, suffix="a", on=date(2026, 1, 5), carer=CARER_ID)

    report = carer_idle.carer_idle(database, **WINDOW)

    assert report.rows == ()
    assert report.share == 0.0


def test_a_backwards_window_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        carer_idle.carer_idle(database, start=date(2026, 2, 1), end=date(2026, 1, 1))


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(capsys, "report", "carer-idle", "--from", "2026-01-01", "--to", "2026-01-31")

    assert [row["carer_reference"] for row in rows]


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys, "report", "carer-idle", "--from", "2026-01-01", "--to", "2026-01-31", "--csv"
    )

    assert status == 0
    assert out.splitlines()[0] == "carer_reference,contracted_minutes_per_week"
