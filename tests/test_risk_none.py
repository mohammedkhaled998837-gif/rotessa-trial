"""Which clients have no risk assessment on record at all.

A client counts when the desk still holds them and the risk record holds nothing for them.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import risk_none
from rotessa.specs.enums import RiskKind, RiskLevel
from rotessa.store import risks as risk_store
from rotessa.store.database import Database
from rotessa.store.records import ClientRisk
from tests.cli_harness import json_ok, run, seed
from tests.factories import CLIENT_ID

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))


def an_assessment(database: Database) -> None:
    """One assessment for the seeded client."""
    risk_store.insert(
        database,
        ClientRisk(
            id="risk_one",
            client_id=CLIENT_ID,
            kind=RiskKind.FALLS,
            level=RiskLevel.LOW,
            assessment="assessed at home",
            assessed_on=date(2025, 12, 1),
            review_due_on=date(2026, 12, 1),
            created_at=CLOCK.now(),
            created_by="manager",
        ),
    )


def test_a_client_with_nothing_on_record_is_counted(database: Database, seeded: None) -> None:
    report = risk_none.risk_none(database)

    assert report.clients_on_books == 1
    assert report.clients == 1
    assert report.share == 1.0


def test_a_client_with_an_assessment_is_not_counted(database: Database, seeded: None) -> None:
    an_assessment(database)

    report = risk_none.risk_none(database)

    assert report.rows == ()
    assert report.share == 0.0


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(capsys, "report", "risk-none")

    assert [row["client_reference"] for row in rows]


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(capsys, "report", "risk-none", "--csv")

    assert status == 0
    assert out.splitlines()[0] == "client_reference"
