"""Which active carers have no document of a given kind on record.

A carer is counted when they are active on the books and hold no document of the kind asked for.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import credential_missing
from rotessa.specs.enums import CredentialKind
from rotessa.store import credentials as credential_store
from rotessa.store.database import Database
from rotessa.store.records import CarerCredential
from tests.cli_harness import json_ok, run, seed
from tests.factories import CARER_ID

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))


def a_document(database: Database, *, kind: CredentialKind) -> None:
    """One carer document."""
    credential_store.insert(
        database,
        CarerCredential(
            id="cred_one",
            carer_id=CARER_ID,
            kind=kind,
            reference="REF-1",
            issued_on=date(2025, 1, 1),
            expires_on=date(2028, 1, 1),
            note="",
            created_at=CLOCK.now(),
            created_by="desk",
        ),
    )


def test_a_carer_with_no_document_of_the_kind_is_counted(database: Database, seeded: None) -> None:
    report = credential_missing.credential_missing(database, kind=CredentialKind.DBS)

    assert report.carers_on_books == 1
    assert report.carers == 1
    assert report.share == 1.0
    assert report.kind == "dbs"


def test_a_carer_holding_the_document_is_not_counted(database: Database, seeded: None) -> None:
    a_document(database, kind=CredentialKind.DBS)

    report = credential_missing.credential_missing(database, kind=CredentialKind.DBS)

    assert report.rows == ()
    assert report.share == 0.0


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(capsys, "report", "credential-missing", "--kind", "dbs")

    assert [row["carer_reference"] for row in rows]


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(capsys, "report", "credential-missing", "--kind", "dbs", "--csv")

    assert status == 0
    assert out.splitlines()[0] == "carer_reference"
