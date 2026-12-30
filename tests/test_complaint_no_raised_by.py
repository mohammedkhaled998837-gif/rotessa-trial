"""Complaints that do not say who raised them."""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import complaint_no_raised_by
from rotessa.errors import InputError
from rotessa.specs.enums import ComplaintState
from rotessa.store import complaints as complaint_store
from rotessa.store.database import Database
from rotessa.store.records import Complaint
from tests.cli_harness import json_ok, run, seed
from tests.factories import CLIENT_ID, Window

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))
WINDOW: Window = {"start": date(2026, 1, 1), "end": date(2026, 1, 31)}


def a_complaint(database: Database, *, reference: str, raised_by: str) -> None:
    """One complaint, with or without somebody attached to it."""
    complaint_store.insert(
        database,
        Complaint(
            id=f"cmp_{reference}",
            reference=reference,
            client_id=CLIENT_ID,
            raised_by=raised_by,
            received_on=date(2026, 1, 8),
            summary="the evening carer kept leaving early",
            acknowledged_on=None,
            responded_on=None,
            closed_on=None,
            outcome="",
            state=ComplaintState.OPEN,
            created_at=CLOCK.now(),
            created_by="office",
        ),
    )


def test_a_complaint_with_nobody_attached_is_listed(database: Database, seeded: None) -> None:
    a_complaint(database, reference="CMP-10", raised_by="  ")

    report = complaint_no_raised_by.complaint_no_raised_by(database, **WINDOW)

    assert [row.reference for row in report.rows] == ["CMP-10"]
    assert report.rows[0].client_reference == "CLI-0001"
    assert report.received == 1


def test_a_complaint_with_somebody_attached_is_left_out(database: Database, seeded: None) -> None:
    a_complaint(database, reference="CMP-11", raised_by="her daughter, Amina")

    report = complaint_no_raised_by.complaint_no_raised_by(database, **WINDOW)

    assert report.rows == ()
    assert report.received == 1


def test_a_backwards_window_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        complaint_no_raised_by.complaint_no_raised_by(
            database, start=date(2026, 2, 1), end=date(2026, 1, 1)
        )


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(
        capsys, "report", "complaint-no-raised-by", "--from", "2026-01-01", "--to", "2026-01-31"
    )

    assert rows == []


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys,
        "report",
        "complaint-no-raised-by",
        "--from",
        "2026-01-01",
        "--to",
        "2026-01-31",
        "--csv",
    )

    assert status == 0
    assert out.splitlines()[0] == "reference,client_reference,received_on,state,summary"
