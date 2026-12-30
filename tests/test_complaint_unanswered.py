"""Which complaints were never answered, and how long they have been waiting.

A complaint is unanswered when it has no response date on or before the day the report is run.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import complaint_unanswered
from rotessa.specs.enums import ComplaintState
from rotessa.store import complaints as complaint_store
from rotessa.store.database import Database
from rotessa.store.records import Complaint
from tests.cli_harness import json_ok, run, seed

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))


def a_complaint(
    database: Database,
    *,
    reference: str,
    received_on: date,
    acknowledged_on: date | None = None,
    responded_on: date | None = None,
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
            closed_on=None,
            outcome="",
            state=ComplaintState.OPEN,
            created_at=CLOCK.now(),
            created_by="desk",
        ),
    )


def test_a_complaint_with_no_answer_is_counted_with_its_wait(
    database: Database, seeded: None
) -> None:
    a_complaint(database, reference="CMP-1", received_on=date(2026, 1, 1))

    report = complaint_unanswered.complaint_unanswered(database, as_of=date(2026, 3, 1))

    assert report.complaints == 1
    assert report.unacknowledged == 1
    assert report.rows[0].waiting_days == 59
    assert report.longest_wait == 59


def test_an_answered_complaint_is_not_counted(database: Database, seeded: None) -> None:
    a_complaint(
        database,
        reference="CMP-2",
        received_on=date(2026, 1, 2),
        acknowledged_on=date(2026, 1, 4),
        responded_on=date(2026, 1, 9),
    )

    report = complaint_unanswered.complaint_unanswered(database, as_of=date(2026, 3, 1))

    assert report.rows == ()


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(capsys, "report", "complaint-unanswered", "--as-of", "2026-03-01")

    assert rows == []


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(capsys, "report", "complaint-unanswered", "--as-of", "2026-03-01", "--csv")

    assert status == 0
    assert out.splitlines()[0] == ("reference,received_on,raised_by,acknowledged,waiting_days")
