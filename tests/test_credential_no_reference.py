"""Clearances with no certificate number."""

from __future__ import annotations

from datetime import datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import credential_no_reference
from rotessa.specs.enums import CredentialKind
from rotessa.store import credentials as credential_store
from rotessa.store.database import Database
from tests.cli_harness import json_ok, run, seed
from tests.factories import CARER_ID

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))


def a_credential(database: Database, *, reference: str) -> None:
    """One clearance for the seeded carer."""
    credential_store.insert(
        database,
        credential_store.to_record(
            {
                "id": "crd_one",
                "carer_id": CARER_ID,
                "kind": str(CredentialKind.DBS),
                "reference": reference,
                "issued_on": "2025-01-01",
                "expires_on": "2027-01-01",
                "note": "",
                "created_at": CLOCK.now().isoformat(),
                "created_by": "manager",
            }
        ),
    )


def test_a_clearance_with_no_number_is_listed(database: Database, seeded: None) -> None:
    before = credential_no_reference.credential_no_reference(database).credentials
    a_credential(database, reference="")

    report = credential_no_reference.credential_no_reference(database)

    assert report.credentials == before + 1
    assert report.rows[-1].kind == str(CredentialKind.DBS)


def test_a_numbered_clearance_is_left_out(database: Database, seeded: None) -> None:
    before = credential_no_reference.credential_no_reference(database).credentials
    a_credential(database, reference="DBS-1234")

    assert credential_no_reference.credential_no_reference(database).credentials == before


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(capsys, "report", "credential-no-reference")

    assert isinstance(rows, list)


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(capsys, "report", "credential-no-reference", "--csv")

    assert status == 0
    assert out.splitlines()[0] == "carer_reference,carer_name,kind,issued_on"
