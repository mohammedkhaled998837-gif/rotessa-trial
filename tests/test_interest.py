"""Interest on late money: the arithmetic, the days counted, and the refusal.

Interest is the one figure in the tool that grows by itself, so the tests are
about the moments it can quietly be wrong: a rounding applied per day instead of
once, a day counted before the money was due, and a rate that was never meant to
be negative.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import billing, collection_reports
from rotessa.errors import InputError
from rotessa.money import daily_interest
from rotessa.store import billing as billing_store
from rotessa.store.database import Database
from tests.cli_harness import a_completed_visit, an_issued_invoice, json_ok, seed
from tests.factories import a_visit

CLOCK = FrozenClock(datetime(2026, 4, 20, 18, 0, tzinfo=timezone.utc))
MONDAY = date(2026, 3, 2)


@pytest.mark.parametrize(
    ("cents", "days", "rate_bp", "expected"),
    [
        (100_000, 365, 800, 8_000),
        (100_000, 182, 800, 3_989),
        (2_400, 30, 825, 16),
        (100_000, 0, 800, 0),
        (0, 30, 800, 0),
        (100_000, 30, 0, 0),
    ],
)
def test_interest_is_annual_over_the_days_late(
    cents: int, days: int, rate_bp: int, expected: int
) -> None:
    assert daily_interest(cents, days=days, rate_bp=rate_bp) == expected


def test_a_negative_number_of_days_earns_nothing() -> None:
    assert daily_interest(100_000, days=-5, rate_bp=800) == 0


@pytest.fixture
def issued(database: Database, seeded: None) -> str:
    """An issued invoice for an hour of care, due on 2026-03-23."""
    a_visit(database, CLOCK.now(), day_on=MONDAY, minutes=60)
    invoice = billing.build_invoice(
        database,
        CLOCK,
        funder_reference="FUN-001",
        period_start=MONDAY,
        period_end=MONDAY + timedelta(days=6),
        actor="billing",
    )
    billing.issue_invoice(
        database, CLOCK, number=invoice.number, actor="billing", issued_on=date(2026, 3, 9)
    )
    return invoice.number


def test_an_invoice_due_today_has_no_interest(database: Database, issued: str) -> None:
    invoice = billing_store.find_invoice(database, issued)
    assert invoice is not None and invoice.due_on is not None

    rows = collection_reports.late_interest(database, as_of=invoice.due_on, rate_bp=800)

    assert rows == []


def test_the_days_counted_are_the_days_the_money_is_late(database: Database, issued: str) -> None:
    invoice = billing_store.find_invoice(database, issued)
    assert invoice is not None and invoice.due_on is not None

    rows = collection_reports.late_interest(
        database, as_of=invoice.due_on + timedelta(days=30), rate_bp=800
    )

    assert [row.days_late for row in rows] == [30]
    assert rows[0].due_cents == 2400
    assert rows[0].interest_cents == daily_interest(2400, days=30, rate_bp=800)


def test_a_negative_rate_is_refused(database: Database, issued: str) -> None:
    with pytest.raises(InputError):
        collection_reports.late_interest(database, as_of=date(2026, 4, 22), rate_bp=-1)


def test_the_command_reports_the_interest(capsys: pytest.CaptureFixture[str], desk: str) -> None:
    seed(capsys)
    a_completed_visit(capsys)
    number = an_issued_invoice(capsys)

    rows = json_ok(capsys, "report", "interest", "--as-of", "2026-05-08", "--rate", "8")

    assert [row["invoice"] for row in rows] == [number]
    assert rows[0]["days_late"] == 30
    assert rows[0]["interest_cents"] == daily_interest(2400, days=30, rate_bp=800)
