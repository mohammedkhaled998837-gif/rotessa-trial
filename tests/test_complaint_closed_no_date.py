"""Complaints closed with no closing day."""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import complaint_closed_no_date
from rotessa.specs.enums import ComplaintState
from rotessa.store import complaints as complaint_store
from rotessa.store.database import Database
from rotessa.store.records import Complaint
from tests.cli_harness import json_ok, run, seed
from tests.factories import CLIENT_ID, Window

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))
WINDOW: Window = {"start": date(2026, 3, 1), "end": date(2026, 3, 31)}


def a_complaint(
    database: Database, *, complaint_id: str, reference: str, closed_on: date | None
) -> None:
    """One complaint on the desk, in whatever closing state it is given."""
    complaint_store.insert(
        database,
        Complaint(
            id=complaint_id,
            reference=reference,
            client_id=CLIENT_ID,
            raised_by="daughter",
            received_on=date(2026, 3, 4),
            summary="carer arrived late",
            acknowledged_on=date(2026, 3, 5),
            responded_on=date(2026, 3, 9),
            closed_on=closed_on,
            outcome="apology and a changed rota",
            state=ComplaintState.CLOSED,
            created_at=CLOCK.now(),
            created_by="desk",
        ),
    )


def test_a_closed_complaint_with_no_closing_day_is_listed(database: Database, seeded: None) -> None:
    a_complaint(database, complaint_id="cmp_a", reference="CMP-001", closed_on=None)

    report = complaint_closed_no_date.complaint_closed_no_date(database, **WINDOW)

    assert [row.reference for row in report.rows] == ["CMP-001"]
    assert report.complaints == 1


def test_a_closed_complaint_with_a_closing_day_is_left_out(
    database: Database, seeded: None
) -> None:
    a_complaint(database, complaint_id="cmp_b", reference="CMP-002", closed_on=date(2026, 3, 12))

    assert complaint_closed_no_date.complaint_closed_no_date(database, **WINDOW).rows == ()


def test_an_open_complaint_with_no_closing_day_is_left_out(
    database: Database, seeded: None
) -> None:
    complaint_store.insert(
        database,
        Complaint(
            id="cmp_c",
            reference="CMP-003",
            client_id=CLIENT_ID,
            raised_by="son",
            received_on=date(2026, 3, 6),
            summary="missing notes",
            acknowledged_on=None,
            responded_on=None,
            closed_on=None,
            outcome="",
            state=ComplaintState.OPEN,
            created_at=CLOCK.now(),
            created_by="desk",
        ),
    )

    assert complaint_closed_no_date.complaint_closed_no_date(database, **WINDOW).rows == ()


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    assert isinstance(
        json_ok(
            capsys,
            "report",
            "complaint-closed-no-date",
            "--from",
            "2026-03-01",
            "--to",
            "2026-03-31",
        ),
        list,
    )


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys,
        "report",
        "complaint-closed-no-date",
        "--from",
        "2026-03-01",
        "--to",
        "2026-03-31",
        "--csv",
    )

    assert status == 0
    assert out.splitlines()[0] == "complaint_id,reference,client_reference,received_on"
