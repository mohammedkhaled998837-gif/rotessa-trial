"""Which carer documents have run out.

A document counts as lapsed when its expiry is on or before the day the report is run.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import credential_lapsed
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
    issued_on: date,
    expires_on: date | None,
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


def test_a_document_past_its_expiry_is_counted_lapsed(database: Database, seeded: None) -> None:
    a_document(
        database,
        suffix="a",
        kind=CredentialKind.RIGHT_TO_WORK,
        issued_on=date(2020, 1, 1),
        expires_on=date(2026, 1, 31),
    )

    report = credential_lapsed.credential_lapsed(database, as_of=date(2026, 3, 1))

    assert report.documents == 1
    assert report.carers == 1
    assert report.rows[0].kind == "right_to_work"
    assert report.rows[0].lapsed_days == 29


def test_a_renewal_in_hand_is_not_counted(database: Database, seeded: None) -> None:
    a_document(
        database,
        suffix="b",
        kind=CredentialKind.DBS,
        issued_on=date(2021, 1, 1),
        expires_on=date(2025, 1, 1),
    )
    a_document(
        database,
        suffix="c",
        kind=CredentialKind.DBS,
        issued_on=date(2025, 2, 1),
        expires_on=date(2028, 2, 1),
    )

    report = credential_lapsed.credential_lapsed(database, as_of=date(2026, 3, 1))

    assert report.rows == ()
    assert report.longest_days == 0


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(capsys, "report", "credential-lapsed", "--as-of", "2026-03-01")

    assert rows == []


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(capsys, "report", "credential-lapsed", "--as-of", "2026-03-01", "--csv")

    assert status == 0
    assert out.splitlines()[0] == "carer_reference,kind,expired_on,lapsed_days"
