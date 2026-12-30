"""Complaints that name no client."""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import complaint_no_client
from rotessa.errors import InputError
from rotessa.specs.enums import ComplaintState
from rotessa.store import complaints as complaint_store
from rotessa.store.database import Database
from tests.cli_harness import json_ok, run, seed
from tests.factories import CLIENT_ID, Window

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))
WINDOW: Window = {"start": date(2026, 1, 1), "end": date(2026, 1, 31)}


def a_complaint(database: Database, *, reference: str, client_id: str | None) -> None:
    """One complaint, attached to a client or to nobody."""
    complaint_store.insert(
        database,
        complaint_store.to_record(
            {
                "id": f"cmp_{reference}",
                "reference": reference,
                "client_id": client_id,
                "raised_by": "family",
                "received_on": "2026-01-05",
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


def test_a_complaint_with_no_client_is_listed(database: Database, seeded: None) -> None:
    a_complaint(database, reference="CMP-1", client_id=None)

    report = complaint_no_client.complaint_no_client(database, **WINDOW)

    assert [row.reference for row in report.rows] == ["CMP-1"]
    assert report.rows[0].raised_by == "family"


def test_a_complaint_with_a_client_is_left_out(database: Database, seeded: None) -> None:
    a_complaint(database, reference="CMP-2", client_id=CLIENT_ID)

    assert complaint_no_client.complaint_no_client(database, **WINDOW).rows == ()


def test_a_backwards_window_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        complaint_no_client.complaint_no_client(
            database, start=date(2026, 2, 1), end=date(2026, 1, 1)
        )


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(
        capsys, "report", "complaint-no-client", "--from", "2026-01-01", "--to", "2026-01-31"
    )

    assert rows == []


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys,
        "report",
        "complaint-no-client",
        "--from",
        "2026-01-01",
        "--to",
        "2026-01-31",
        "--csv",
    )

    assert status == 0
    assert out.splitlines()[0] == "reference,received_on,raised_by,state"
