"""Complaints about clients whose care has ended."""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import complaint_after_client_left
from rotessa.errors import InputError
from rotessa.specs.enums import ClientStatus, ComplaintState
from rotessa.store import complaints as complaint_store
from rotessa.store import parties as client_store
from rotessa.store.database import Database
from rotessa.store.records import Complaint
from tests.cli_harness import json_ok, run, seed
from tests.factories import CLIENT_ID, Window

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))
WINDOW: Window = {"start": date(2026, 1, 1), "end": date(2026, 1, 31)}


def a_complaint(database: Database, *, reference: str) -> None:
    """One complaint about the seeded client."""
    complaint_store.insert(
        database,
        Complaint(
            id=f"cmp_{reference}",
            reference=reference,
            client_id=CLIENT_ID,
            raised_by="her son",
            received_on=date(2026, 1, 9),
            summary="the morning carer kept arriving late",
            acknowledged_on=None,
            responded_on=None,
            closed_on=None,
            outcome="",
            state=ComplaintState.OPEN,
            created_at=CLOCK.now(),
            created_by="office",
        ),
    )


def test_a_complaint_about_a_client_who_left_is_listed(database: Database, seeded: None) -> None:
    client_store.update_client(database, CLIENT_ID, {"status": str(ClientStatus.CLOSED)})
    a_complaint(database, reference="CMP-30")

    report = complaint_after_client_left.complaint_after_client_left(database, **WINDOW)

    assert [row.reference for row in report.rows] == ["CMP-30"]
    assert report.rows[0].client_status == "closed"
    assert report.received == 1


def test_a_complaint_about_an_active_client_is_left_out(database: Database, seeded: None) -> None:
    a_complaint(database, reference="CMP-31")

    report = complaint_after_client_left.complaint_after_client_left(database, **WINDOW)

    assert report.rows == ()
    assert report.received == 1


def test_a_backwards_window_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        complaint_after_client_left.complaint_after_client_left(
            database, start=date(2026, 2, 1), end=date(2026, 1, 1)
        )


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(
        capsys,
        "report",
        "complaint-after-client-left",
        "--from",
        "2026-01-01",
        "--to",
        "2026-01-31",
    )

    assert rows == []


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys,
        "report",
        "complaint-after-client-left",
        "--from",
        "2026-01-01",
        "--to",
        "2026-01-31",
        "--csv",
    )

    assert status == 0
    assert out.splitlines()[0] == (
        "reference,client_reference,client_status,received_on,state,outcome"
    )
