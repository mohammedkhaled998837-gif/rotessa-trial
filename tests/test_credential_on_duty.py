"""Which visits were booked to a carer whose document had run out that day.

A visit counts when a document of the carer had expired on or before the visit's day.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import credential_on_duty
from rotessa.errors import InputError
from rotessa.specs.enums import CredentialKind, VisitState
from rotessa.store import credentials as credential_store
from rotessa.store import visits as visit_store
from rotessa.store.database import Database
from rotessa.store.records import CarerCredential, Visit
from tests.cli_harness import json_ok, run, seed
from tests.factories import CARER_ID, CLIENT_ID, Window

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))

WINDOW: Window = {"start": date(2026, 1, 1), "end": date(2026, 1, 31)}


def a_visit(database: Database, *, suffix: str, on: date) -> None:
    """One visit booked to the seeded carer."""
    visit_store.insert(
        database,
        Visit(
            id=f"vis_{suffix}",
            client_id=CLIENT_ID,
            plan_visit_id=None,
            carer_id=CARER_ID,
            visit_date=on,
            window_start_minute=540,
            window_end_minute=600,
            duration_minutes=60,
            task="personal care",
            required_skill=None,
            state=VisitState.ASSIGNED,
            started_at=None,
            completed_at=None,
            minutes_delivered=None,
            outcome_note=None,
            created_at=CLOCK.now(),
            updated_at=CLOCK.now(),
        ),
    )


def a_document(database: Database, *, kind: CredentialKind, expires_on: date) -> None:
    """One carer document."""
    credential_store.insert(
        database,
        CarerCredential(
            id="cred_one",
            carer_id=CARER_ID,
            kind=kind,
            reference="REF-1",
            issued_on=date(2021, 1, 1),
            expires_on=expires_on,
            note="",
            created_at=CLOCK.now(),
            created_by="desk",
        ),
    )


def test_a_visit_after_the_document_ran_out_is_reported(database: Database, seeded: None) -> None:
    a_document(database, kind=CredentialKind.DBS, expires_on=date(2025, 12, 31))
    a_visit(database, suffix="a", on=date(2026, 1, 6))

    report = credential_on_duty.credential_on_duty(database, **WINDOW)

    assert report.visits == 1
    assert report.rows[0].kind == "dbs"
    assert report.carers == 1


def test_a_visit_while_the_document_was_valid_is_not_reported(
    database: Database, seeded: None
) -> None:
    a_document(database, kind=CredentialKind.DBS, expires_on=date(2026, 6, 30))
    a_visit(database, suffix="b", on=date(2026, 1, 6))

    report = credential_on_duty.credential_on_duty(database, **WINDOW)

    assert report.rows == ()


def test_a_backwards_window_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        credential_on_duty.credential_on_duty(
            database, start=date(2026, 2, 1), end=date(2026, 1, 1)
        )


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(
        capsys, "report", "credential-on-duty", "--from", "2026-01-01", "--to", "2026-01-31"
    )

    assert rows == []


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys,
        "report",
        "credential-on-duty",
        "--from",
        "2026-01-01",
        "--to",
        "2026-01-31",
        "--csv",
    )

    assert status == 0
    assert out.splitlines()[0] == "visit_id,carer_reference,visit_date,kind,expired_on"
