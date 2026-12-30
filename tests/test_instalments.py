"""Schedules a funder agreed to: the split, the dates, and the refusals.

The three ways a schedule can be wrong are all arithmetic or ordering: parts that
do not add up to the balance, dates that run backwards, and a second schedule on a
balance that already has one.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import billing, instalments
from rotessa.errors import InputError, RuleError
from rotessa.store import billing as billing_store
from rotessa.store.database import Database
from tests.cli_harness import a_completed_visit, an_issued_invoice, json_ok, run, seed
from tests.factories import a_visit

CLOCK = FrozenClock(datetime(2026, 4, 20, 18, 0, tzinfo=timezone.utc))
MONDAY = date(2026, 3, 2)


@pytest.fixture
def issued(database: Database, seeded: None) -> str:
    """An issued invoice for an hour of care: 24.00."""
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


def plan(database: Database, number: str, *, parts: int = 3, first: date = date(2026, 4, 15)):
    return instalments.plan(
        database,
        CLOCK,
        number=number,
        parts=parts,
        first_due=first,
        actor="billing",
    )


def test_the_parts_add_up_to_what_is_owed(database: Database, issued: str) -> None:
    agreed = plan(database, issued)

    assert [row.amount_cents for row in agreed] == [800, 800, 800]
    assert sum(row.amount_cents for row in agreed) == 2400


def test_an_uneven_balance_keeps_every_cent(database: Database, issued: str) -> None:
    agreed = plan(database, issued, parts=7)

    amounts = [row.amount_cents for row in agreed]

    assert sum(amounts) == 2400
    assert max(amounts) - min(amounts) <= 1


def test_the_dates_are_spaced_from_the_first(database: Database, issued: str) -> None:
    agreed = plan(database, issued)

    assert [row.due_on for row in agreed] == [
        date(2026, 4, 15),
        date(2026, 5, 15),
        date(2026, 6, 14),
    ]


def test_a_single_instalment_is_refused(database: Database, issued: str) -> None:
    with pytest.raises(InputError):
        plan(database, issued, parts=1)


def test_a_schedule_longer_than_the_ceiling_is_refused(database: Database, issued: str) -> None:
    with pytest.raises(InputError) as caught:
        plan(database, issued, parts=instalments.MAX_PARTS + 1)

    assert "needs a person" in str(caught.value)


def test_a_second_schedule_is_refused(database: Database, issued: str) -> None:
    plan(database, issued)

    with pytest.raises(RuleError) as caught:
        plan(database, issued)

    assert "already has a schedule" in str(caught.value)


def test_a_draft_cannot_be_scheduled(database: Database, seeded: None) -> None:
    a_visit(database, CLOCK.now(), day_on=MONDAY, minutes=60)
    draft = billing.build_invoice(
        database,
        CLOCK,
        funder_reference="FUN-001",
        period_start=MONDAY,
        period_end=MONDAY + timedelta(days=6),
        actor="billing",
    )

    with pytest.raises(RuleError):
        plan(database, draft.number)


def test_a_settled_invoice_has_nothing_to_schedule(database: Database, issued: str) -> None:
    invoice = billing_store.find_invoice(database, issued)
    assert invoice is not None
    billing_store.update_invoice(database, invoice.id, {"state": "paid"})

    with pytest.raises(RuleError):
        plan(database, issued)


def test_the_due_report_shows_the_parts_that_have_come_round(
    database: Database, issued: str
) -> None:
    plan(database, issued)

    rows = instalments.due(database, as_of=date(2026, 5, 20))

    assert [row.sequence for row in rows] == [1, 2]
    assert [row.days_overdue for row in rows] == [35, 5]


def test_the_command_agrees_a_schedule_and_reads_it_back(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)
    a_completed_visit(capsys)
    number = an_issued_invoice(capsys)

    agreed = json_ok(
        capsys, "invoice", "plan", number, "--instalments", "3", "--first", "2026-04-15"
    )
    assert [row["amount_cents"] for row in agreed] == [800, 800, 800]
    listed = json_ok(capsys, "invoice", "instalments", number)
    assert [row["due_on"] for row in listed] == ["2026-04-15", "2026-05-15", "2026-06-14"]
    due = json_ok(capsys, "report", "instalments", "--as-of", "2026-05-20")
    assert [row["sequence"] for row in due] == [1, 2]


def test_a_schedule_can_be_withdrawn_with_a_reason(database: Database, issued: str) -> None:
    plan(database, issued)

    parts = instalments.cancel(
        database, CLOCK, number=issued, reason="funder paid in full", actor="billing"
    )

    assert parts == 3
    assert instalments.schedule_for(database, issued) == []


def test_cancelling_needs_a_reason(database: Database, issued: str) -> None:
    plan(database, issued)

    with pytest.raises(InputError):
        instalments.cancel(database, CLOCK, number=issued, reason=" ", actor="billing")


def test_cancelling_an_invoice_with_no_schedule_is_refused(database: Database, issued: str) -> None:
    with pytest.raises(RuleError) as caught:
        instalments.cancel(database, CLOCK, number=issued, reason="none", actor="billing")

    assert "no schedule" in str(caught.value)


def test_a_withdrawn_schedule_leaves_the_due_list(database: Database, issued: str) -> None:
    plan(database, issued)
    instalments.cancel(database, CLOCK, number=issued, reason="paid in full", actor="billing")

    assert instalments.due(database, as_of=date(2026, 6, 30)) == []


def test_the_command_withdraws_a_schedule(capsys: pytest.CaptureFixture[str], desk: str) -> None:
    seed(capsys)
    a_completed_visit(capsys)
    number = an_issued_invoice(capsys)
    json_ok(capsys, "invoice", "plan", number, "--instalments", "2", "--first", "2026-04-15")

    status, out, _ = run(capsys, "invoice", "plan-cancel", number, "--reason", "paid in full")

    assert status == 0
    assert "2 parts" in out
    assert json_ok(capsys, "invoice", "instalments", number) == []


def test_the_instalments_can_be_added_up_per_funder(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)
    a_completed_visit(capsys)
    number = an_issued_invoice(capsys)
    run(capsys, "invoice", "plan", number, "--instalments", "3", "--first", "2026-04-01")

    rows = json_ok(capsys, "report", "instalments", "--as-of", "2026-05-01", "--by-funder")

    assert len(rows) == 1
    assert rows[0]["funder"] == "FUN-001"
    assert rows[0]["amount_cents"] > 0


def test_the_instalment_totals_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)
    a_completed_visit(capsys)
    number = an_issued_invoice(capsys)
    run(capsys, "invoice", "plan", number, "--instalments", "3", "--first", "2026-04-01")

    status, out, _ = run(
        capsys, "report", "instalments", "--as-of", "2026-05-01", "--by-funder", "--csv"
    )

    rows = [line.split(",") for line in out.strip().splitlines()]
    assert status == 0
    assert rows[0] == ["funder", "invoices", "amount"]
    assert rows[1][0] == "FUN-001"


def test_the_instalments_can_be_grouped_by_month(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)
    a_completed_visit(capsys)
    number = an_issued_invoice(capsys)
    run(capsys, "invoice", "plan", number, "--instalments", "3", "--first", "2026-04-01")

    rows = json_ok(capsys, "report", "instalments", "--as-of", "2026-05-01", "--by-month")

    assert [row["month"] for row in rows] == ["2026-04", "2026-05"]
    assert rows[0]["amount_cents"] > 0


def test_the_instalment_months_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)
    a_completed_visit(capsys)
    number = an_issued_invoice(capsys)
    run(capsys, "invoice", "plan", number, "--instalments", "3", "--first", "2026-04-01")

    status, out, _ = run(
        capsys, "report", "instalments", "--as-of", "2026-05-01", "--by-month", "--csv"
    )

    rows = [line.split(",") for line in out.strip().splitlines()]
    assert status == 0
    assert rows[0] == ["month", "lines", "amount"]
    assert rows[1][0] == "2026-04"
