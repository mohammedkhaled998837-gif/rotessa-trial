"""Which clients on the books had no visit in the window.

A client is inactive when the desk still holds them and no visit in the window names them.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import client_inactive
from rotessa.errors import InputError
from rotessa.specs.enums import VisitState
from rotessa.store import visits as visit_store
from rotessa.store.database import Database
from rotessa.store.records import Visit
from tests.cli_harness import json_ok, run, seed
from tests.factories import CLIENT_ID, Window

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))

WINDOW: Window = {"start": date(2026, 1, 1), "end": date(2026, 1, 31)}


def a_visit(database: Database, *, suffix: str, on: date) -> None:
    """One visit for the seeded client."""
    visit_store.insert(
        database,
        Visit(
            id=f"vis_{suffix}",
            client_id=CLIENT_ID,
            plan_visit_id=None,
            carer_id=None,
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


def test_a_client_with_no_visit_is_inactive(database: Database, seeded: None) -> None:
    report = client_inactive.client_inactive(database, **WINDOW)

    assert report.clients_on_books == 1
    assert report.inactive == 1
    assert report.share == 1.0


def test_a_client_with_a_visit_is_not_inactive(database: Database, seeded: None) -> None:
    a_visit(database, suffix="a", on=date(2026, 1, 6))

    report = client_inactive.client_inactive(database, **WINDOW)

    assert report.rows == ()
    assert report.share == 0.0


def test_a_backwards_window_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        client_inactive.client_inactive(database, start=date(2026, 2, 1), end=date(2026, 1, 1))


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(
        capsys, "report", "client-inactive", "--from", "2026-01-01", "--to", "2026-01-31"
    )

    assert [row["client_reference"] for row in rows]


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys, "report", "client-inactive", "--from", "2026-01-01", "--to", "2026-01-31", "--csv"
    )

    assert status == 0
    assert out.splitlines()[0] == "client_reference"
