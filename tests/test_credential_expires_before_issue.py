"""Carer documents that lapsed before they were issued."""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import credential_expires_before_issue
from rotessa.specs.enums import CredentialKind
from rotessa.store import credentials as credential_store
from rotessa.store.database import Database
from rotessa.store.records import CarerCredential
from tests.cli_harness import json_ok, run, seed
from tests.factories import CARER_ID, Window

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))
WINDOW: Window = {"start": date(2026, 3, 1), "end": date(2026, 3, 31)}


def a_credential(
    database: Database, *, credential_id: str, issued_on: date, expires_on: date | None
) -> None:
    """One document for the seeded carer, with whatever dates it is given."""
    credential_store.insert(
        database,
        CarerCredential(
            id=credential_id,
            carer_id=CARER_ID,
            kind=CredentialKind.DBS,
            reference="DBS-991",
            issued_on=issued_on,
            expires_on=expires_on,
            note="",
            created_at=CLOCK.now(),
            created_by="desk",
        ),
    )


def test_a_document_that_lapsed_before_it_was_issued_is_listed(
    database: Database, seeded: None
) -> None:
    a_credential(
        database, credential_id="cred_a", issued_on=date(2026, 3, 9), expires_on=date(2026, 3, 2)
    )

    report = credential_expires_before_issue.credential_expires_before_issue(database, **WINDOW)

    assert [row.credential_id for row in report.rows] == ["cred_a"]
    assert report.rows[0].days_short == 7


def test_a_document_that_runs_out_after_issue_is_left_out(database: Database, seeded: None) -> None:
    a_credential(
        database, credential_id="cred_b", issued_on=date(2026, 3, 9), expires_on=date(2026, 3, 20)
    )

    assert (
        credential_expires_before_issue.credential_expires_before_issue(database, **WINDOW).rows
        == ()
    )


def test_a_document_with_no_expiry_is_left_out(database: Database, seeded: None) -> None:
    a_credential(database, credential_id="cred_c", issued_on=date(2026, 3, 9), expires_on=None)

    assert (
        credential_expires_before_issue.credential_expires_before_issue(database, **WINDOW).rows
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
            "credential-expires-before-issue",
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
        "credential-expires-before-issue",
        "--from",
        "2026-03-01",
        "--to",
        "2026-03-31",
        "--csv",
    )

    assert status == 0
    assert out.splitlines()[0] == (
        "credential_id,carer_reference,kind,issued_on,expires_on,days_short"
    )
