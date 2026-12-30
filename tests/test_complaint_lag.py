"""How long a complaint takes to answer and to close.

Every step is counted from the day the complaint was received, and a step that has not happened
is unknown rather than zero, so an open complaint cannot flatter the median.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import complaint_lag
from rotessa.errors import InputError
from rotessa.specs.enums import ComplaintState
from rotessa.store import complaints as complaint_store
from rotessa.store.database import Database
from rotessa.store.records import Complaint
from tests.cli_harness import json_ok, run, seed
from tests.factories import Window

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))

WINDOW: Window = {"start": date(2026, 3, 1), "end": date(2026, 3, 31)}


def a_complaint(
    database: Database,
    *,
    reference: str = "CMP-0001",
    received_on: date = date(2026, 3, 2),
    acknowledged_on: date | None = date(2026, 3, 3),
    responded_on: date | None = date(2026, 3, 6),
    closed_on: date | None = date(2026, 3, 11),
    state: ComplaintState = ComplaintState.CLOSED,
    outcome: str = "upheld",
) -> None:
    """One complaint with the days each step happened on."""
    complaint_store.insert(
        database,
        Complaint(
            id=f"cmp_{reference}",
            reference=reference,
            client_id=None,
            raised_by="family",
            received_on=received_on,
            summary="late visit",
            acknowledged_on=acknowledged_on,
            responded_on=responded_on,
            closed_on=closed_on,
            outcome=outcome,
            state=state,
            created_at=CLOCK.now(),
            created_by="manager",
        ),
    )


def test_each_step_is_counted_from_the_day_it_was_received(
    database: Database, seeded: None
) -> None:
    a_complaint(database)

    report = complaint_lag.complaint_lag(database, **WINDOW)

    row = report.rows[0]
    assert row.acknowledged_days == 1
    assert row.responded_days == 4
    assert row.closed_days == 9
    assert report.closed_median_days == 9


def test_an_open_complaint_has_no_closing_time(database: Database, seeded: None) -> None:
    a_complaint(database, closed_on=None, responded_on=None, state=ComplaintState.OPEN)

    report = complaint_lag.complaint_lag(database, **WINDOW)

    assert report.rows[0].closed_days is None
    assert report.closed == ()
    assert report.closed_median_days is None
    assert report.acknowledged_median_days == 1


def test_the_slowest_to_close_comes_first(database: Database, seeded: None) -> None:
    a_complaint(database, reference="CMP-0001", closed_on=date(2026, 3, 5))
    a_complaint(database, reference="CMP-0002", closed_on=date(2026, 3, 20))

    report = complaint_lag.complaint_lag(database, **WINDOW)

    assert [row.reference for row in report.rows] == ["CMP-0002", "CMP-0001"]
    assert report.closed_median_days == 10


def test_a_backwards_window_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        complaint_lag.complaint_lag(database, start=date(2026, 4, 1), end=date(2026, 3, 1))


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(capsys, "report", "complaint-lag", "--from", "2026-03-01", "--to", "2026-03-31")

    assert rows == []


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys, "report", "complaint-lag", "--from", "2026-03-01", "--to", "2026-03-31", "--csv"
    )

    assert status == 0
    assert out.splitlines()[0] == (
        "reference,received_on,outcome,state,acknowledged_days,responded_days,closed_days"
    )
