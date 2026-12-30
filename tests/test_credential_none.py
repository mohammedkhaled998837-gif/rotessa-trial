"""Active carers holding no credential at all."""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import credential_none
from rotessa.specs.enums import CredentialKind
from rotessa.store import credentials as credential_store
from rotessa.store.database import Database
from tests.cli_harness import json_ok, run, seed
from tests.factories import CARER_ID

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))


def test_an_active_carer_with_nothing_on_file_is_listed(database: Database, seeded: None) -> None:
    report = credential_none.credential_none(database)

    assert [row.carer_reference for row in report.rows] == ["CAR-001"]
    assert report.active_carers == 1
    assert report.share == 100.0


def test_a_carer_with_a_credential_is_left_out(database: Database, seeded: None) -> None:
    credential_store.insert(
        database,
        credential_store.to_record(
            {
                "id": "crd_one",
                "carer_id": CARER_ID,
                "kind": str(CredentialKind.DBS),
                "reference": "DBS-1",
                "issued_on": date(2025, 1, 1).isoformat(),
                "expires_on": date(2027, 1, 1).isoformat(),
                "note": "",
                "created_at": "2025-01-01T09:00:00+00:00",
                "created_by": "manager",
            }
        ),
    )

    assert credential_none.credential_none(database).rows == ()


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(capsys, "report", "credential-none")

    assert isinstance(rows, list)


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(capsys, "report", "credential-none", "--csv")

    assert status == 0
    assert out.splitlines()[0] == "carer_reference,carer_name"
