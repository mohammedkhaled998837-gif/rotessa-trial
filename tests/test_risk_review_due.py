"""Which client risks come up for review in each month.

An assessment is read against the month its review falls due in, so the figure is work to plan.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import risk_review_due
from rotessa.errors import InputError
from rotessa.specs.enums import RiskKind, RiskLevel
from rotessa.store import risks as risk_store
from rotessa.store.database import Database
from rotessa.store.records import ClientRisk
from tests.cli_harness import json_ok, run, seed
from tests.factories import CLIENT_ID, Window

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))

WINDOW: Window = {"start": date(2026, 1, 1), "end": date(2026, 2, 28)}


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


def test_a_review_is_counted_in_the_month_it_falls_due(database: Database, seeded: None) -> None:
    a_risk(
        database,
        suffix="a",
        level=RiskLevel.HIGH,
        assessed_on=date(2025, 11, 1),
        review_due_on=date(2026, 1, 20),
    )
    a_risk(
        database,
        suffix="b",
        level=RiskLevel.LOW,
        assessed_on=date(2025, 11, 2),
        review_due_on=date(2026, 1, 25),
    )

    report = risk_review_due.risk_review_due(database, **WINDOW)

    january = report.months[0]
    assert (january.reviews, january.high, january.low) == (2, 1, 1)
    assert january.high_share == 0.5
    assert january.clients == 1


def test_a_month_with_nothing_due_has_no_share(database: Database, seeded: None) -> None:
    a_risk(
        database,
        suffix="c",
        level=RiskLevel.MEDIUM,
        assessed_on=date(2025, 12, 1),
        review_due_on=date(2026, 1, 5),
    )

    report = risk_review_due.risk_review_due(database, **WINDOW)

    assert report.months[1].high_share is None
    assert report.reviews == 1


def test_a_backwards_window_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        risk_review_due.risk_review_due(database, start=date(2026, 3, 1), end=date(2026, 2, 1))


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(
        capsys, "report", "risk-review-due", "--from", "2026-01-01", "--to", "2026-02-28"
    )

    assert [row["month"] for row in rows] == ["2026-01", "2026-02"]


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys, "report", "risk-review-due", "--from", "2026-01-01", "--to", "2026-02-28", "--csv"
    )

    assert status == 0
    assert out.splitlines()[0] == "month,reviews,high,medium,low,clients,high_share"
