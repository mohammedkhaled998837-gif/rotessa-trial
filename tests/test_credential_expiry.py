"""Which carer documents run out in each month.

A carer is counted once for each month they appear in, so the carer figure is people to chase rather
than documents to chase.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import credential_expiry
from rotessa.errors import InputError
from rotessa.specs.enums import CredentialKind
from rotessa.store import credentials as credential_store
from rotessa.store.database import Database
from rotessa.store.records import CarerCredential
from tests.cli_harness import json_ok, run, seed
from tests.factories import CARER_ID, Window

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))

WINDOW: Window = {"start": date(2026, 1, 1), "end": date(2026, 3, 31)}


def a_document(
    database: Database,
    *,
    suffix: str,
    kind: CredentialKind,
    expires_on: date | None,
    carer_id: str = CARER_ID,
) -> None:
    """One carer document."""
    credential_store.insert(
        database,
        CarerCredential(
            id=f"cred_{suffix}",
            carer_id=carer_id,
            kind=kind,
            reference=f"REF-{suffix}",
            issued_on=date(2025, 1, 5) + timedelta(days=ord(suffix[0])),
            expires_on=expires_on,
            note="",
            created_at=CLOCK.now(),
            created_by="desk",
        ),
    )


def test_documents_are_counted_against_the_month_they_run_out(
    database: Database, seeded: None
) -> None:
    a_document(database, suffix="a", kind=CredentialKind.DBS, expires_on=date(2026, 2, 3))
    a_document(database, suffix="b", kind=CredentialKind.FIRST_AID, expires_on=date(2026, 2, 20))
    a_document(database, suffix="c", kind=CredentialKind.MEDICATION, expires_on=date(2026, 3, 1))

    report = credential_expiry.credential_expiry(database, **WINDOW)

    assert [month.documents for month in report.months] == [0, 2, 1]
    assert report.months[1].carers == 1
    assert report.months[1].worst_kind == "dbs"
    assert report.documents == 3


def test_a_document_with_no_expiry_is_not_counted(database: Database, seeded: None) -> None:
    a_document(database, suffix="d", kind=CredentialKind.RIGHT_TO_WORK, expires_on=None)

    report = credential_expiry.credential_expiry(database, **WINDOW)

    assert report.documents == 0
    assert report.months[0].worst_kind is None


def test_a_backwards_window_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        credential_expiry.credential_expiry(database, start=date(2026, 4, 1), end=date(2026, 3, 1))


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(
        capsys, "report", "credential-expiry", "--from", "2026-01-01", "--to", "2026-03-31"
    )

    assert [row["month"] for row in rows] == ["2026-01", "2026-02", "2026-03"]


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys,
        "report",
        "credential-expiry",
        "--from",
        "2026-01-01",
        "--to",
        "2026-03-31",
        "--csv",
    )

    assert status == 0
    assert out.splitlines()[0] == "month,kind,documents,carers"
