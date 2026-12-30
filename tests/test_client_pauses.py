"""How long each client's care was suspended, and the visits that went with it.

The days are counted inside the window only, so a pause that straddles its start or its end counts
for the part that falls inside, and the visits are the ones cancelled on a paused day.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import client_pauses
from rotessa.errors import InputError
from rotessa.specs.enums import VisitState
from rotessa.store import pauses as pause_store
from rotessa.store.database import Database
from rotessa.store.records import ClientPause
from tests.cli_harness import json_ok, run, seed
from tests.factories import (
    CLIENT_ID,
    Window,
    a_visit,
    a_visit_written_before_the_pause_guard,
)

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))

WINDOW: Window = {"start": date(2026, 3, 1), "end": date(2026, 3, 31)}


def a_pause(database: Database, *, starts_on: date, ends_on: date, key: str = "1") -> None:
    """One stretch of days when the seeded client's care was suspended."""
    pause_store.insert(
        database,
        ClientPause(
            id=f"pause_{key}",
            client_id=CLIENT_ID,
            starts_on=starts_on,
            ends_on=ends_on,
            reason="hospital",
            created_at=CLOCK.now(),
            created_by="manager",
        ),
    )


def test_the_days_of_a_pause_are_counted(database: Database, seeded: None) -> None:
    a_pause(database, starts_on=date(2026, 3, 10), ends_on=date(2026, 3, 14))

    report = client_pauses.client_pauses(database, **WINDOW)

    assert report.rows[0].pauses == 1
    assert report.rows[0].days == 5
    assert report.rows[0].longest_days == 5
    assert report.days == 5


def test_a_pause_that_straddles_the_window_is_counted_for_its_part(
    database: Database, seeded: None
) -> None:
    a_pause(database, starts_on=date(2026, 2, 20), ends_on=date(2026, 3, 4))

    report = client_pauses.client_pauses(database, **WINDOW)

    assert report.rows[0].days == 4


def test_the_visits_cancelled_on_a_paused_day_are_counted(database: Database, seeded: None) -> None:
    a_pause(database, starts_on=date(2026, 3, 10), ends_on=date(2026, 3, 14))
    a_visit_written_before_the_pause_guard(
        database, CLOCK.now(), day_on=date(2026, 3, 11), state=VisitState.CANCELLED
    )
    a_visit(database, CLOCK.now(), day_on=date(2026, 3, 20), state=VisitState.CANCELLED)

    report = client_pauses.client_pauses(database, **WINDOW)

    assert report.rows[0].cancelled_visits == 1
    assert report.rows[0].cancelled_minutes == 60


def test_a_backwards_window_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        client_pauses.client_pauses(database, start=date(2026, 4, 1), end=date(2026, 3, 1))


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(capsys, "report", "client-pauses", "--from", "2026-03-01", "--to", "2026-03-31")

    assert rows == []


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys, "report", "client-pauses", "--from", "2026-03-01", "--to", "2026-03-31", "--csv"
    )

    assert status == 0
    assert out.splitlines()[0] == (
        "client_reference,client_name,pauses,days,longest_days,cancelled_visits,cancelled_minutes"
    )
