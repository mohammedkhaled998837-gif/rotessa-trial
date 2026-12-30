"""How many complaints come in a month, and how long they take to close.

A month counts the complaints received in it and, of those, the ones closed since, so the
two numbers are about the same complaints and a quiet month does not look slow.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import complaint_trend
from rotessa.errors import InputError
from rotessa.specs.enums import ComplaintState
from rotessa.store import complaints as complaint_store
from rotessa.store.database import Database
from rotessa.store.records import Complaint
from tests.cli_harness import json_ok, run, seed
from tests.factories import CLIENT_ID

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))


def a_complaint(
    database: Database, *, received_on: date, closed_on: date | None, reference: str = "CMP-0001"
) -> None:
    """One complaint, closed or still open."""
    complaint_store.insert(
        database,
        Complaint(
            id=f"cmp_{reference}",
            reference=reference,
            client_id=CLIENT_ID,
            raised_by="daughter",
            received_on=received_on,
            summary="late again",
            acknowledged_on=received_on,
            responded_on=None,
            closed_on=closed_on,
            outcome="upheld" if closed_on else "",
            state=ComplaintState.CLOSED if closed_on else ComplaintState.OPEN,
            created_at=CLOCK.now(),
            created_by="manager",
        ),
    )


def test_a_closed_complaint_counts_its_days(database: Database, seeded: None) -> None:
    a_complaint(database, received_on=date(2026, 2, 2), closed_on=date(2026, 2, 6))

    trend = complaint_trend.complaint_trend(database, start=date(2026, 1, 1), end=date(2026, 3, 31))

    february = next(month for month in trend.months if month.month_start.month == 2)
    assert (february.received, february.closed, february.average_days) == (1, 1, 4)
    assert trend.average_days == 4


def test_an_open_complaint_is_not_counted_as_closed(database: Database, seeded: None) -> None:
    a_complaint(database, received_on=date(2026, 2, 2), closed_on=None)

    trend = complaint_trend.complaint_trend(database, start=date(2026, 1, 1), end=date(2026, 3, 31))

    february = next(month for month in trend.months if month.month_start.month == 2)
    assert (february.received, february.closed) == (1, 0)
    assert february.average_days == 0


def test_a_quiet_month_keeps_its_row(database: Database, seeded: None) -> None:
    trend = complaint_trend.complaint_trend(database, start=date(2026, 1, 1), end=date(2026, 3, 31))

    assert [month.month_start.isoformat()[:7] for month in trend.months] == [
        "2026-01",
        "2026-02",
        "2026-03",
    ]
    assert trend.received == 0


def test_a_backwards_window_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        complaint_trend.complaint_trend(database, start=date(2026, 4, 1), end=date(2026, 3, 1))


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(
        capsys, "report", "complaint-trend", "--from", "2026-03-01", "--to", "2026-03-31"
    )

    assert rows == [{"month": "2026-03", "received": 0, "closed": 0, "average_days": 0}]


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys, "report", "complaint-trend", "--from", "2026-03-01", "--to", "2026-03-31", "--csv"
    )

    assert status == 0
    assert out.splitlines()[0] == "month,received,closed,closed_days,average_days"
    assert out.splitlines()[1] == "2026-03,0,0,0,0"
