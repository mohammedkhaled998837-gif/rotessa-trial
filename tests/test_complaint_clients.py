"""Which clients the complaints are about.

One client with four complaints is a care plan to look at while four clients with one each is a bad
month, and a complaint about nobody in particular is counted apart rather than dropped.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import complaint_clients
from rotessa.errors import InputError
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
    reference: str,
    client_id: str | None = CLIENT_ID,
    outcome: str = "upheld",
) -> None:
    """One complaint about a client, or about nobody in particular."""
    complaint_store.insert(
        database,
        Complaint(
            id=f"cmp_{reference}",
            reference=reference,
            client_id=client_id,
            raised_by="family",
            received_on=date(2026, 3, 4),
            summary="late visit",
            acknowledged_on=date(2026, 3, 5),
            responded_on=date(2026, 3, 9),
            closed_on=date(2026, 3, 12),
            outcome=outcome,
            state=ComplaintState.CLOSED,
            created_at=CLOCK.now(),
            created_by="manager",
        ),
    )


def test_the_complaints_are_counted_against_their_client(database: Database, seeded: None) -> None:
    a_complaint(database, reference="CMP-0001")
    a_complaint(database, reference="CMP-0002")
    a_complaint(database, reference="CMP-0003", outcome="not upheld")

    report = complaint_clients.complaint_clients(database, **WINDOW)

    assert report.clients == 1
    assert report.rows[0].complaints == 3
    assert report.rows[0].upheld == 2
    assert report.complaints == 3


def test_a_complaint_about_nobody_is_counted_apart(database: Database, seeded: None) -> None:
    a_complaint(database, reference="CMP-0001", client_id=None)

    report = complaint_clients.complaint_clients(database, **WINDOW)

    assert report.rows == ()
    assert report.unnamed == 1
    assert report.complaints == 1


def test_a_backwards_window_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        complaint_clients.complaint_clients(database, start=date(2026, 4, 1), end=date(2026, 3, 1))


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(
        capsys, "report", "complaint-clients", "--from", "2026-03-01", "--to", "2026-03-31"
    )

    assert rows == []


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys, "report", "complaint-clients", "--from", "2026-03-01", "--to", "2026-03-31", "--csv"
    )

    assert status == 0
    assert out.splitlines()[0] == "client_reference,client_name,complaints,upheld"
