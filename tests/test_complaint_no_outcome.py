"""Closed complaints that say nothing about how they ended."""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import complaint_no_outcome
from rotessa.errors import InputError
from rotessa.specs.enums import ComplaintState
from rotessa.store import complaints as complaint_store
from rotessa.store.database import Database
from rotessa.store.records import Complaint
from tests.cli_harness import json_ok, run, seed
from tests.factories import CLIENT_ID, Window

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))
WINDOW: Window = {"start": date(2026, 1, 1), "end": date(2026, 1, 31)}


def a_complaint(database: Database, *, reference: str, state: ComplaintState, outcome: str) -> None:
    """One complaint, closed or not, with whatever was written as its outcome."""
    complaint_store.insert(
        database,
        Complaint(
            id=f"cmp_{reference}",
            reference=reference,
            client_id=CLIENT_ID,
            raised_by="daughter",
            received_on=date(2026, 1, 8),
            summary="the carer was late three mornings running",
            acknowledged_on=date(2026, 1, 9),
            responded_on=date(2026, 1, 15),
            closed_on=date(2026, 1, 20) if state == ComplaintState.CLOSED else None,
            outcome=outcome,
            state=state,
            created_at=CLOCK.now(),
            created_by="office",
        ),
    )


def test_a_closed_complaint_with_no_outcome_is_listed(database: Database, seeded: None) -> None:
    a_complaint(database, reference="CMP-1", state=ComplaintState.CLOSED, outcome="")

    report = complaint_no_outcome.complaint_no_outcome(database, **WINDOW)

    assert [row.reference for row in report.rows] == ["CMP-1"]
    assert report.rows[0].client_reference == "CLI-0001"
    assert report.closed == 1


def test_a_closed_complaint_with_an_outcome_is_left_out(database: Database, seeded: None) -> None:
    a_complaint(
        database,
        reference="CMP-2",
        state=ComplaintState.CLOSED,
        outcome="the rota was changed and the family told",
    )

    report = complaint_no_outcome.complaint_no_outcome(database, **WINDOW)

    assert report.rows == ()
    assert report.closed == 1


def test_a_complaint_still_open_is_not_counted(database: Database, seeded: None) -> None:
    a_complaint(database, reference="CMP-3", state=ComplaintState.OPEN, outcome="")

    report = complaint_no_outcome.complaint_no_outcome(database, **WINDOW)

    assert report.rows == ()
    assert report.closed == 0


def test_a_backwards_window_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        complaint_no_outcome.complaint_no_outcome(
            database, start=date(2026, 2, 1), end=date(2026, 1, 1)
        )


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(
        capsys, "report", "complaint-no-outcome", "--from", "2026-01-01", "--to", "2026-01-31"
    )

    assert rows == []


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys,
        "report",
        "complaint-no-outcome",
        "--from",
        "2026-01-01",
        "--to",
        "2026-01-31",
        "--csv",
    )

    assert status == 0
    assert out.splitlines()[0] == "reference,client_reference,received_on,closed_on"
