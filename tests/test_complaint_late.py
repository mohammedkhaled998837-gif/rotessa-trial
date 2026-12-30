"""Which complaints were answered late.

A complaint is late when its answer came more than the target days after it was received.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import complaint_late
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
    responded_on: date | None = None,
) -> None:
    """One complaint, answered or not."""
    complaint_store.insert(
        database,
        Complaint(
            id=f"cmp_{reference}",
            reference=reference,
            client_id=None,
            raised_by="family",
            received_on=received_on,
            summary="late visit",
            acknowledged_on=received_on,
            responded_on=responded_on,
            closed_on=responded_on,
            outcome="",
            state=ComplaintState.OPEN if responded_on is None else ComplaintState.CLOSED,
            created_at=CLOCK.now(),
            created_by="desk",
        ),
    )


def test_a_slow_answer_is_counted_with_its_days_over(database: Database, seeded: None) -> None:
    a_complaint(
        database,
        reference="CMP-1",
        received_on=date(2026, 1, 1),
        responded_on=date(2026, 2, 10),
    )
    a_complaint(
        database,
        reference="CMP-2",
        received_on=date(2026, 1, 1),
        responded_on=date(2026, 1, 20),
    )

    report = complaint_late.complaint_late(database, **WINDOW)

    assert report.answered == 2
    assert report.late == 1
    assert report.rows[0].days_taken == 40
    assert report.rows[0].days_over == 12
    assert report.share == 0.5


def test_an_unanswered_complaint_is_not_counted_here(database: Database, seeded: None) -> None:
    a_complaint(database, reference="CMP-3", received_on=date(2026, 1, 5))

    report = complaint_late.complaint_late(database, **WINDOW)

    assert report.answered == 0
    assert report.share is None


def test_a_target_can_be_given(database: Database, seeded: None) -> None:
    a_complaint(
        database,
        reference="CMP-4",
        received_on=date(2026, 1, 1),
        responded_on=date(2026, 1, 11),
    )

    report = complaint_late.complaint_late(database, **WINDOW, target_days=5)

    assert report.late == 1
    assert report.rows[0].days_over == 5


def test_a_negative_target_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        complaint_late.complaint_late(database, **WINDOW, target_days=-1)


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(capsys, "report", "complaint-late", "--from", "2026-01-01", "--to", "2026-02-28")

    assert rows == []


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys, "report", "complaint-late", "--from", "2026-01-01", "--to", "2026-02-28", "--csv"
    )

    assert status == 0
    assert out.splitlines()[0] == ("reference,received_on,answered_on,days_taken,days_over")
