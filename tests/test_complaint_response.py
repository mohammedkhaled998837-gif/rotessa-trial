"""How quickly complaints were acknowledged and answered, month by month.

Every figure is counted off the complaint's own dates, so a complaint with no answer yet counts as
received and not as answered.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import complaint_response
from rotessa.errors import InputError
from rotessa.specs.enums import ComplaintState
from rotessa.store import complaints as complaint_store
from rotessa.store.database import Database
from rotessa.store.records import Complaint
from tests.cli_harness import json_ok, run, seed
from tests.factories import Window

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))

WINDOW: Window = {"start": date(2026, 1, 1), "end": date(2026, 2, 28)}


def a_complaint(
    database: Database,
    *,
    reference: str,
    received_on: date,
    acknowledged_on: date | None = None,
    responded_on: date | None = None,
    closed_on: date | None = None,
) -> None:
    """One complaint with the dates it reached each step."""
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
            outcome="",
            state=ComplaintState.OPEN if closed_on is None else ComplaintState.CLOSED,
            created_at=CLOCK.now(),
            created_by="desk",
        ),
    )


def test_a_month_means_over_the_complaints_that_reached_the_step(
    database: Database, seeded: None
) -> None:
    a_complaint(
        database,
        reference="CMP-1",
        received_on=date(2026, 1, 2),
        acknowledged_on=date(2026, 1, 4),
        responded_on=date(2026, 1, 10),
    )
    a_complaint(
        database,
        reference="CMP-2",
        received_on=date(2026, 1, 20),
        acknowledged_on=date(2026, 1, 24),
    )

    report = complaint_response.complaint_response(database, **WINDOW)

    january = report.months[0]
    assert (january.received, january.acknowledged, january.responded) == (2, 2, 1)
    assert january.mean_acknowledge_days == 3.0
    assert january.mean_respond_days == 8.0
    assert january.mean_close_days is None


def test_a_month_with_nothing_counts_as_zero_not_as_missing(
    database: Database, seeded: None
) -> None:
    a_complaint(database, reference="CMP-3", received_on=date(2026, 1, 5))

    report = complaint_response.complaint_response(database, **WINDOW)

    assert [month.received for month in report.months] == [1, 0]
    assert report.months[1].mean_acknowledge_days is None


def test_unanswered_complaints_are_counted_against_the_window(
    database: Database, seeded: None
) -> None:
    a_complaint(database, reference="CMP-4", received_on=date(2026, 2, 3))
    a_complaint(
        database,
        reference="CMP-5",
        received_on=date(2026, 2, 4),
        acknowledged_on=date(2026, 2, 5),
        responded_on=date(2026, 2, 9),
    )

    report = complaint_response.complaint_response(database, **WINDOW)

    assert report.unanswered == 1
    assert report.received == 2


def test_a_backwards_window_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        complaint_response.complaint_response(
            database, start=date(2026, 3, 1), end=date(2026, 2, 1)
        )


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(
        capsys, "report", "complaint-response", "--from", "2026-01-01", "--to", "2026-02-28"
    )

    assert [row["month"] for row in rows] == ["2026-01", "2026-02"]


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys,
        "report",
        "complaint-response",
        "--from",
        "2026-01-01",
        "--to",
        "2026-02-28",
        "--csv",
    )

    assert status == 0
    assert out.splitlines()[0] == (
        "month,received,acknowledged,responded,closed,"
        "mean_acknowledge_days,mean_respond_days,mean_close_days"
    )
