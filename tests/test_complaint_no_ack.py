"""Complaints nobody acknowledged past the timescale."""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import complaint_no_ack
from rotessa.errors import InputError
from rotessa.specs.enums import ComplaintState
from rotessa.store import complaints as complaint_store
from rotessa.store.database import Database
from tests.cli_harness import json_ok, run, seed
from tests.factories import Window

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))
WINDOW: Window = {"start": date(2026, 1, 1), "end": date(2026, 1, 31)}


def a_complaint(database: Database, *, reference: str, received_on: date) -> None:
    """One complaint with no acknowledgement."""
    complaint_store.insert(
        database,
        complaint_store.to_record(
            {
                "id": f"cmp_{reference}",
                "reference": reference,
                "client_id": None,
                "raised_by": "family",
                "received_on": received_on.isoformat(),
                "summary": "the carer was late",
                "acknowledged_on": None,
                "responded_on": None,
                "closed_on": None,
                "outcome": "",
                "state": str(ComplaintState.OPEN),
                "created_at": CLOCK.now().isoformat(),
                "created_by": "manager",
            }
        ),
    )


def test_an_unacknowledged_complaint_past_the_timescale_is_listed(
    database: Database, seeded: None
) -> None:
    a_complaint(database, reference="CMP-1", received_on=date(2026, 1, 5))

    report = complaint_no_ack.complaint_no_ack(database, **WINDOW)

    assert report.complaints == 1
    assert report.rows[0].reference == "CMP-1"
    assert report.rows[0].days_waiting == 26
    assert report.rows[0].answered is False


def test_a_complaint_inside_the_timescale_is_left_out(database: Database, seeded: None) -> None:
    a_complaint(database, reference="CMP-2", received_on=date(2026, 1, 30))

    assert complaint_no_ack.complaint_no_ack(database, **WINDOW).rows == ()


def test_a_backwards_window_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        complaint_no_ack.complaint_no_ack(database, start=date(2026, 2, 1), end=date(2026, 1, 1))


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(
        capsys, "report", "complaint-no-ack", "--from", "2026-01-01", "--to", "2026-01-31"
    )

    assert rows == []


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys,
        "report",
        "complaint-no-ack",
        "--from",
        "2026-01-01",
        "--to",
        "2026-01-31",
        "--csv",
    )

    assert status == 0
    assert out.splitlines()[0] == "reference,received_on,days_waiting,answered"
