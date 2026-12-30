"""Which carer documents run out soon.

A document is due when its expiry falls after the day the report is run and inside the horizon.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import credential_due
from rotessa.specs.enums import CredentialKind
from rotessa.store import credentials as credential_store
from rotessa.store.database import Database
from rotessa.store.records import CarerCredential
from tests.cli_harness import json_ok, run, seed
from tests.factories import CARER_ID

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))


def a_document(
    database: Database,
    *,
    suffix: str,
    kind: CredentialKind,
    expires_on: date | None,
    issued_on: date = date(2023, 1, 1),
) -> None:
    """One carer document."""
    credential_store.insert(
        database,
        CarerCredential(
            id=f"cred_{suffix}",
            carer_id=CARER_ID,
            kind=kind,
            reference=f"REF-{suffix}",
            issued_on=issued_on,
            expires_on=expires_on,
            note="",
            created_at=CLOCK.now(),
            created_by="desk",
        ),
    )


def test_a_document_inside_the_horizon_is_named(database: Database, seeded: None) -> None:
    a_document(database, suffix="a", kind=CredentialKind.DBS, expires_on=date(2026, 3, 20))

    report = credential_due.credential_due(database, as_of=date(2026, 3, 1), horizon_days=30)

    assert report.documents == 1
    assert report.rows[0].days_left == 19
    assert report.rows[0].kind == "dbs"


def test_a_document_further_out_is_not_named(database: Database, seeded: None) -> None:
    a_document(database, suffix="b", kind=CredentialKind.DBS, expires_on=date(2027, 1, 1))

    report = credential_due.credential_due(database, as_of=date(2026, 3, 1))

    assert report.rows == ()


def test_a_document_already_gone_is_not_counted_as_due(database: Database, seeded: None) -> None:
    a_document(database, suffix="c", kind=CredentialKind.FIRST_AID, expires_on=date(2026, 2, 1))

    report = credential_due.credential_due(database, as_of=date(2026, 3, 1))

    assert report.rows == ()


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(capsys, "report", "credential-due", "--as-of", "2026-03-01")

    assert rows == []


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(capsys, "report", "credential-due", "--as-of", "2026-03-01", "--csv")

    assert status == 0
    assert out.splitlines()[0] == "carer_reference,kind,expires_on,days_left"
