"""Which client risks are past their review.

An assessment is past its review when the review was due on or before the day the report is run.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import risk_review_lapsed
from rotessa.specs.enums import RiskKind, RiskLevel
from rotessa.store import risks as risk_store
from rotessa.store.database import Database
from rotessa.store.records import ClientRisk
from tests.cli_harness import json_ok, run, seed
from tests.factories import CLIENT_ID

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))


def a_risk(
    database: Database,
    *,
    suffix: str,
    level: RiskLevel,
    assessed_on: date,
    review_due_on: date,
) -> None:
    """One assessed risk for the seeded client."""
    risk_store.insert(
        database,
        ClientRisk(
            id=f"risk_{suffix}",
            client_id=CLIENT_ID,
            kind=RiskKind.FALLS,
            level=level,
            assessment="assessed at home",
            assessed_on=assessed_on,
            review_due_on=review_due_on,
            created_at=CLOCK.now(),
            created_by="manager",
        ),
    )


def test_a_review_past_its_date_is_counted_with_its_wait(database: Database, seeded: None) -> None:
    a_risk(
        database,
        suffix="a",
        level=RiskLevel.HIGH,
        assessed_on=date(2025, 6, 1),
        review_due_on=date(2025, 12, 1),
    )

    report = risk_review_lapsed.risk_review_lapsed(database, as_of=date(2026, 3, 1))

    assert report.reviews == 1
    assert report.high == 1
    assert report.rows[0].overdue_days == 90


def test_a_later_assessment_supersedes_the_lapsed_review(database: Database, seeded: None) -> None:
    a_risk(
        database,
        suffix="b",
        level=RiskLevel.MEDIUM,
        assessed_on=date(2025, 6, 1),
        review_due_on=date(2025, 12, 1),
    )
    a_risk(
        database,
        suffix="c",
        level=RiskLevel.MEDIUM,
        assessed_on=date(2026, 1, 10),
        review_due_on=date(2026, 7, 10),
    )

    report = risk_review_lapsed.risk_review_lapsed(database, as_of=date(2026, 3, 1))

    assert report.rows == ()


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(capsys, "report", "risk-review-lapsed", "--as-of", "2026-03-01")

    assert rows == []


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(capsys, "report", "risk-review-lapsed", "--as-of", "2026-03-01", "--csv")

    assert status == 0
    assert out.splitlines()[0] == "client_reference,kind,level,review_due_on,overdue_days"
