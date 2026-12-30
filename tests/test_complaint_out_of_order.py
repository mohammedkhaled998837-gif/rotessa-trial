"""Complaints whose own dates run backwards."""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import complaint_out_of_order
from rotessa.errors import InputError
from rotessa.specs.enums import ComplaintState
from rotessa.store import complaints as complaint_store
from rotessa.store.database import Database
from rotessa.store.records import Complaint
from tests.cli_harness import json_ok, run, seed
from tests.factories import CLIENT_ID, Window

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))
WINDOW: Window = {"start": date(2026, 1, 1), "end": date(2026, 1, 31)}


def a_complaint(
    database: Database,
    *,
    reference: str,
    acknowledged_on: date | None,
    responded_on: date | None,
    closed_on: date | None,
) -> None:
    """One complaint with whatever dates are given."""
    complaint_store.insert(
        database,
        Complaint(
            id=f"cmp_{reference}",
            reference=reference,
            client_id=CLIENT_ID,
            raised_by="her son",
            received_on=date(2026, 1, 10),
            summary="the evening carer kept leaving early",
            acknowledged_on=acknowledged_on,
            responded_on=responded_on,
            closed_on=closed_on,
            outcome="rota changed" if closed_on is not None else "",
            state=ComplaintState.CLOSED if closed_on is not None else ComplaintState.OPEN,
            created_at=CLOCK.now(),
            created_by="office",
        ),
    )


def test_an_answer_before_the_acknowledgement_is_listed(database: Database, seeded: None) -> None:
    a_complaint(
        database,
        reference="CMP-40",
        acknowledged_on=date(2026, 1, 14),
        responded_on=date(2026, 1, 12),
        closed_on=None,
    )

    report = complaint_out_of_order.complaint_out_of_order(database, **WINDOW)

    assert [row.reference for row in report.rows] == ["CMP-40"]
    assert report.rows[0].what_is_wrong == "answered before it was acknowledged"


def test_a_closure_before_the_answer_is_listed(database: Database, seeded: None) -> None:
    a_complaint(
        database,
        reference="CMP-41",
        acknowledged_on=date(2026, 1, 11),
        responded_on=date(2026, 1, 20),
        closed_on=date(2026, 1, 15),
    )

    report = complaint_out_of_order.complaint_out_of_order(database, **WINDOW)

    assert report.rows[0].what_is_wrong == "closed before it was answered"


def test_a_complaint_in_order_is_left_out(database: Database, seeded: None) -> None:
    a_complaint(
        database,
        reference="CMP-42",
        acknowledged_on=date(2026, 1, 11),
        responded_on=date(2026, 1, 15),
        closed_on=date(2026, 1, 20),
    )

    assert complaint_out_of_order.complaint_out_of_order(database, **WINDOW).rows == ()


def test_a_backwards_window_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        complaint_out_of_order.complaint_out_of_order(
            database, start=date(2026, 2, 1), end=date(2026, 1, 1)
        )


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(
        capsys, "report", "complaint-out-of-order", "--from", "2026-01-01", "--to", "2026-01-31"
    )

    assert rows == []


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys,
        "report",
        "complaint-out-of-order",
        "--from",
        "2026-01-01",
        "--to",
        "2026-01-31",
        "--csv",
    )

    assert status == 0
    assert out.splitlines()[0] == (
        "reference,received_on,acknowledged_on,responded_on,closed_on,problem"
    )
