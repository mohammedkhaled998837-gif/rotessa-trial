"""A funder's arrears limit: when a new invoice is refused, and when it is not.

The refusal is the point of the feature, so the tests are about the boundary: one
cent under the limit still invoices, the limit itself refuses, and a funder with no
limit is never refused however much is late.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import arrears, billing
from rotessa.errors import InputError, RuleError
from rotessa.store.database import Database
from tests.cli_harness import a_completed_visit, an_issued_invoice, json_ok, seed
from tests.factories import a_visit

CLOCK = FrozenClock(datetime(2026, 4, 20, 18, 0, tzinfo=timezone.utc))
MONDAY = date(2026, 3, 2)
LATER = date(2026, 5, 2)


def an_overdue_invoice(database: Database) -> str:
    """One issued invoice for 24.00, due and unpaid."""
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


def next_invoice(database: Database, *, today: date) -> str:
    """Build the following week's invoice with the clock moved on."""
    a_visit(
        database,
        datetime.combine(today, datetime.min.time(), tzinfo=timezone.utc),
        day_on=today,
        minutes=60,
    )
    later = FrozenClock(datetime.combine(today, datetime.min.time(), tzinfo=timezone.utc))
    invoice = billing.build_invoice(
        database,
        later,
        funder_reference="FUN-001",
        period_start=today,
        period_end=today + timedelta(days=6),
        actor="billing",
    )
    return invoice.number


def test_no_limit_never_refuses(database: Database, seeded: None) -> None:
    an_overdue_invoice(database)

    assert next_invoice(database, today=LATER)


def test_the_limit_itself_refuses(database: Database, seeded: None) -> None:
    an_overdue_invoice(database)
    arrears.set_arrears_limit(
        database, CLOCK, funder_reference="FUN-001", limit_cents=2400, actor="sam"
    )

    with pytest.raises(RuleError) as caught:
        next_invoice(database, today=LATER)

    assert "arrears limit" in str(caught.value)


def test_a_limit_above_the_debt_still_invoices(database: Database, seeded: None) -> None:
    an_overdue_invoice(database)
    arrears.set_arrears_limit(
        database, CLOCK, funder_reference="FUN-001", limit_cents=2401, actor="sam"
    )

    assert next_invoice(database, today=LATER)


def test_the_limit_is_recorded_on_the_funder(database: Database, seeded: None) -> None:
    updated = arrears.set_arrears_limit(
        database, CLOCK, funder_reference="FUN-001", limit_cents=50_000, actor="sam"
    )

    assert updated.arrears_limit_cents == 50_000


def test_a_negative_limit_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        arrears.set_arrears_limit(
            database, CLOCK, funder_reference="FUN-001", limit_cents=-1, actor="sam"
        )


def test_a_zero_limit_removes_it(database: Database, seeded: None) -> None:
    arrears.set_arrears_limit(
        database, CLOCK, funder_reference="FUN-001", limit_cents=2400, actor="sam"
    )
    arrears.set_arrears_limit(
        database, CLOCK, funder_reference="FUN-001", limit_cents=0, actor="sam"
    )
    an_overdue_invoice(database)

    assert next_invoice(database, today=LATER)


def test_the_overdue_figure_is_the_ageing_figure_for_one_funder(
    database: Database, seeded: None
) -> None:
    an_overdue_invoice(database)

    assert arrears.overdue_for(database, funder_reference="FUN-001", as_of=LATER) == 2400
    assert arrears.overdue_for(database, funder_reference="FUN-999", as_of=LATER) == 0


def test_the_command_sets_the_limit(capsys: pytest.CaptureFixture[str], desk: str) -> None:
    seed(capsys)
    a_completed_visit(capsys)
    an_issued_invoice(capsys)

    updated = json_ok(capsys, "funder", "limit", "FUN-001", "--amount", "500.00")

    assert updated["reference"] == "FUN-001"
    assert updated["arrears_limit_cents"] == 50_000
