"""Clearances recorded with no expiry, so nothing comes up for renewal."""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import credential_no_expiry
from rotessa.specs.enums import CredentialKind
from rotessa.store import credentials as credential_store
from rotessa.store.database import Database
from tests.cli_harness import json_ok, run, seed
from tests.factories import CARER_ID

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))


def a_credential(database: Database, *, expires_on: date | None) -> None:
    """One clearance for the seeded carer."""
    credential_store.insert(
        database,
        credential_store.to_record(
            {
                "id": "crd_one",
                "carer_id": CARER_ID,
                "kind": str(CredentialKind.DBS),
                "reference": "DBS-1",
                "issued_on": "2025-01-01",
                "expires_on": None if expires_on is None else expires_on.isoformat(),
                "note": "",
                "created_at": CLOCK.now().isoformat(),
                "created_by": "manager",
            }
        ),
    )


def test_a_clearance_with_no_expiry_is_listed(database: Database, seeded: None) -> None:
    before = credential_no_expiry.credential_no_expiry(database).credentials
    a_credential(database, expires_on=None)

    report = credential_no_expiry.credential_no_expiry(database)

    assert report.credentials == before + 1
    assert report.rows[-1].carer_reference == "CAR-001"
    assert report.rows[-1].kind == str(CredentialKind.DBS)


def test_a_clearance_with_an_expiry_is_left_out(database: Database, seeded: None) -> None:
    before = credential_no_expiry.credential_no_expiry(database).credentials
    a_credential(database, expires_on=date(2027, 1, 1))

    assert credential_no_expiry.credential_no_expiry(database).credentials == before


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(capsys, "report", "credential-no-expiry")

    assert isinstance(rows, list)


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(capsys, "report", "credential-no-expiry", "--csv")

    assert status == 0
    assert out.splitlines()[0] == "carer_reference,carer_name,kind,reference,issued_on"
