"""Complaints acknowledged after they were closed."""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import complaint_acknowledged_after_close
from rotessa.specs.enums import ComplaintState
from rotessa.store import complaints as complaint_store
from rotessa.store.database import Database
from rotessa.store.records import Complaint
from tests.cli_harness import json_ok, run, seed
from tests.factories import CLIENT_ID, Window

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))
WINDOW: Window = {"start": date(2026, 3, 1), "end": date(2026, 3, 31)}


def a_complaint(
    database: Database,
    *,
    complaint_id: str,
    reference: str,
    acknowledged_on: date | None,
    closed_on: date | None,
) -> None:
    """One complaint with whatever acknowledgement and closing days it is given."""
    complaint_store.insert(
        database,
        Complaint(
            id=complaint_id,
            reference=reference,
            client_id=CLIENT_ID,
            raised_by="daughter",
            received_on=date(2026, 3, 4),
            summary="carer arrived late",
            acknowledged_on=acknowledged_on,
            responded_on=date(2026, 3, 9),
            closed_on=closed_on,
            outcome="apology and a changed rota",
            state=ComplaintState.CLOSED,
            created_at=CLOCK.now(),
            created_by="desk",
        ),
    )


def test_a_complaint_acknowledged_after_it_closed_is_listed(
    database: Database, seeded: None
) -> None:
    a_complaint(
        database,
        complaint_id="cmp_a",
        reference="CMP-101",
        acknowledged_on=date(2026, 3, 14),
        closed_on=date(2026, 3, 12),
    )

    report = complaint_acknowledged_after_close.complaint_acknowledged_after_close(
        database, **WINDOW
    )

    assert [row.reference for row in report.rows] == ["CMP-101"]
    assert report.rows[0].days_after == 2


def test_a_complaint_acknowledged_before_it_closed_is_left_out(
    database: Database, seeded: None
) -> None:
    a_complaint(
        database,
        complaint_id="cmp_b",
        reference="CMP-102",
        acknowledged_on=date(2026, 3, 5),
        closed_on=date(2026, 3, 12),
    )

    assert (
        complaint_acknowledged_after_close.complaint_acknowledged_after_close(
            database, **WINDOW
        ).rows
        == ()
    )


def test_an_open_complaint_with_no_closure_is_left_out(database: Database, seeded: None) -> None:
    a_complaint(
        database,
        complaint_id="cmp_c",
        reference="CMP-103",
        acknowledged_on=date(2026, 3, 14),
        closed_on=None,
    )

    assert (
        complaint_acknowledged_after_close.complaint_acknowledged_after_close(
            database, **WINDOW
        ).rows
        == ()
    )


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    assert isinstance(
        json_ok(
            capsys,
            "report",
            "complaint-acknowledged-after-close",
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
        "complaint-acknowledged-after-close",
        "--from",
        "2026-03-01",
        "--to",
        "2026-03-31",
        "--csv",
    )

    assert status == 0
    assert out.splitlines()[0] == (
        "complaint_id,reference,client_reference,received_on,acknowledged_on,closed_on"
    )
