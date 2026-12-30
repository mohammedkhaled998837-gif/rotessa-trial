"""Which clients have no risk assessment of a given kind.

A client counts when the desk still holds them and no assessment of the kind names them.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import risk_missing
from rotessa.specs.enums import RiskKind, RiskLevel
from rotessa.store import risks as risk_store
from rotessa.store.database import Database
from rotessa.store.records import ClientRisk
from tests.cli_harness import json_ok, run, seed
from tests.factories import CLIENT_ID

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))


def a_risk(database: Database, *, kind: RiskKind) -> None:
    """One assessment for the seeded client."""
    risk_store.insert(
        database,
        ClientRisk(
            id="risk_one",
            client_id=CLIENT_ID,
            kind=kind,
            level=RiskLevel.LOW,
            assessment="assessed at home",
            assessed_on=date(2025, 12, 1),
            review_due_on=date(2026, 12, 1),
            created_at=CLOCK.now(),
            created_by="manager",
        ),
    )


def test_a_client_with_no_assessment_of_the_kind_is_counted(
    database: Database, seeded: None
) -> None:
    report = risk_missing.risk_missing(database, kind=RiskKind.FALLS)

    assert report.clients_on_books == 1
    assert report.clients == 1
    assert report.share == 1.0
    assert report.kind == "falls"


def test_a_client_assessed_is_not_counted(database: Database, seeded: None) -> None:
    a_risk(database, kind=RiskKind.FALLS)

    report = risk_missing.risk_missing(database, kind=RiskKind.FALLS)

    assert report.rows == ()
    assert report.share == 0.0


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(capsys, "report", "risk-missing", "--kind", "falls")

    assert [row["client_reference"] for row in rows]


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(capsys, "report", "risk-missing", "--kind", "falls", "--csv")

    assert status == 0
    assert out.splitlines()[0] == "client_reference"
