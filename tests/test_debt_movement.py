"""The debt ledger: five movements, rolled forward, and nothing quietly dropped.

A reconciliation is only worth reading if it adds up, so the tests hold the
arithmetic: the closing figure of a month is the opening figure of the next, the
last closing figure is what the funders owe, and a month with no movement keeps
the balance instead of vanishing from the table.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from itertools import pairwise

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import billing, debt_movement, payments, refunds, write_offs
from rotessa.errors import InputError
from rotessa.specs.enums import PaymentMethod
from rotessa.store import billing as billing_store
from rotessa.store.database import Database
from tests.cli_harness import a_completed_visit, an_issued_invoice, json_ok, run, seed
from tests.factories import a_visit

CLOCK = FrozenClock(datetime(2026, 4, 20, 18, 0, tzinfo=timezone.utc))
MONDAY = date(2026, 3, 2)


def an_invoice(database: Database, *, issued_on: date = date(2026, 3, 9)) -> str:
    """One issued invoice for 24.00 on the seeded desk."""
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
        database, CLOCK, number=invoice.number, actor="billing", issued_on=issued_on
    )
    return invoice.number


def test_the_month_holds_the_invoice_it_was_issued_in(database: Database, seeded: None) -> None:
    an_invoice(database)

    months = debt_movement.debt_movement(database, start=date(2026, 3, 1), end=date(2026, 3, 31))

    assert len(months) == 1
    assert months[0].invoiced_cents == 2400
    assert months[0].closing_cents == 2400


def test_a_payment_comes_off_the_month_it_arrived(database: Database, seeded: None) -> None:
    number = an_invoice(database)
    payments.record_payment(
        database,
        CLOCK,
        number=number,
        amount_cents=1000,
        received_on=date(2026, 4, 3),
        method=PaymentMethod.BANK_TRANSFER,
        actor="billing",
    )

    months = debt_movement.debt_movement(database, start=date(2026, 3, 1), end=date(2026, 4, 30))

    assert [month.received_cents for month in months] == [0, 1000]
    assert [month.closing_cents for month in months] == [2400, 1400]


def test_each_month_opens_where_the_last_one_closed(database: Database, seeded: None) -> None:
    number = an_invoice(database)
    payments.record_payment(
        database,
        CLOCK,
        number=number,
        amount_cents=600,
        received_on=date(2026, 3, 20),
        method=PaymentMethod.BANK_TRANSFER,
        actor="billing",
    )

    months = debt_movement.debt_movement(database, start=date(2026, 2, 1), end=date(2026, 5, 31))

    for earlier, later in pairwise(months):
        assert later.opening_cents == earlier.closing_cents


def test_a_month_with_nothing_in_it_keeps_the_balance(database: Database, seeded: None) -> None:
    an_invoice(database)

    months = debt_movement.debt_movement(database, start=date(2026, 3, 1), end=date(2026, 5, 31))

    assert [month.month_start for month in months] == [
        date(2026, 3, 1),
        date(2026, 4, 1),
        date(2026, 5, 1),
    ]
    assert [month.closing_cents for month in months] == [2400, 2400, 2400]


def test_a_credit_reduces_the_claim_it_corrects(database: Database, seeded: None) -> None:
    number = an_invoice(database)
    payments.credit_invoice(
        database,
        CLOCK,
        number=number,
        amount_cents=400,
        reason="two visits cancelled",
        actor="billing",
        issued_on=date(2026, 3, 15),
    )

    months = debt_movement.debt_movement(database, start=date(2026, 3, 1), end=date(2026, 3, 31))

    assert months[0].credited_cents == 400
    assert months[0].closing_cents == 2000


def test_a_refund_puts_the_money_back_on_the_debt(database: Database, seeded: None) -> None:
    number = an_invoice(database)
    payments.record_payment(
        database,
        CLOCK,
        number=number,
        amount_cents=2400,
        received_on=date(2026, 3, 12),
        method=PaymentMethod.BANK_TRANSFER,
        actor="billing",
    )
    refunds.refund(
        database,
        CLOCK,
        number=number,
        amount_cents=500,
        reason="overpaid",
        actor="billing",
        refunded_on=date(2026, 3, 18),
    )

    months = debt_movement.debt_movement(database, start=date(2026, 3, 1), end=date(2026, 3, 31))

    assert months[0].refunded_cents == 500
    assert months[0].closing_cents == 500


def test_a_write_off_takes_the_balance_out(database: Database, seeded: None) -> None:
    number = an_invoice(database)
    write_offs.write_off(
        database,
        CLOCK,
        number=number,
        amount_cents=900,
        reason="funder will not pay",
        actor="billing",
        written_off_on=date(2026, 3, 25),
    )

    months = debt_movement.debt_movement(database, start=date(2026, 3, 1), end=date(2026, 3, 31))

    assert months[0].written_off_cents == 900
    assert months[0].closing_cents == 1500


def test_the_last_closing_figure_is_what_the_funders_owe(database: Database, seeded: None) -> None:
    number = an_invoice(database)
    payments.record_payment(
        database,
        CLOCK,
        number=number,
        amount_cents=400,
        received_on=date(2026, 3, 20),
        method=PaymentMethod.BANK_TRANSFER,
        actor="billing",
    )

    months = debt_movement.debt_movement(database, start=date(2026, 1, 1), end=date(2026, 12, 31))

    assert months[-1].closing_cents == billing_store.total_outstanding(database)


def test_another_funder_is_not_in_the_ledger(database: Database, seeded: None) -> None:
    an_invoice(database)

    months = debt_movement.debt_movement(
        database, start=date(2026, 3, 1), end=date(2026, 3, 31), funder_reference="FUN-999"
    )

    assert [month.closing_cents for month in months] == [0]


def test_the_opening_figure_counts_what_happened_before_the_window(
    database: Database, seeded: None
) -> None:
    an_invoice(database, issued_on=date(2026, 2, 10))

    months = debt_movement.debt_movement(database, start=date(2026, 3, 1), end=date(2026, 3, 31))

    assert months[0].invoiced_cents == 0
    assert months[0].opening_cents == 2400
    assert months[0].closing_cents == 2400


def test_a_backwards_window_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        debt_movement.debt_movement(database, start=date(2026, 4, 1), end=date(2026, 3, 1))


def test_the_command_rolls_the_balance_forward(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)
    a_completed_visit(capsys)
    number = an_issued_invoice(capsys)
    run(capsys, "invoice", "pay", number, "--amount", "10.00", "--on", "2026-04-10")

    report = json_ok(
        capsys, "report", "debt-movement", "--from", "2026-03-01", "--to", "2026-04-30"
    )

    assert [month["month"] for month in report] == ["2026-03", "2026-04"]
    assert report[0]["invoiced_cents"] == 2400
    assert report[0]["closing_cents"] == report[1]["opening_cents"]
    assert report[1]["received_cents"] == 1000
    assert report[1]["closing_cents"] == 1400


def test_the_command_writes_a_file(capsys: pytest.CaptureFixture[str], desk: str) -> None:
    seed(capsys)
    a_completed_visit(capsys)
    an_issued_invoice(capsys)

    status, out, _ = run(
        capsys, "report", "debt-movement", "--from", "2026-03-01", "--to", "2026-03-31", "--csv"
    )

    rows = [line.split(",") for line in out.strip().splitlines()]
    assert status == 0
    assert rows[0] == [
        "month",
        "opening",
        "invoiced",
        "credited",
        "received",
        "refunded",
        "written_off",
        "closing",
    ]
    assert all(len(row) == 8 for row in rows)
    assert rows[1][2] == "24.00"


def test_the_command_can_ask_about_one_funder(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)
    a_completed_visit(capsys)
    an_issued_invoice(capsys)

    ours = json_ok(
        capsys,
        "report",
        "debt-movement",
        "--from",
        "2026-03-01",
        "--to",
        "2026-03-31",
        "--funder",
        "FUN-001",
    )
    theirs = json_ok(
        capsys,
        "report",
        "debt-movement",
        "--from",
        "2026-03-01",
        "--to",
        "2026-03-31",
        "--funder",
        "FUN-999",
    )

    assert ours[0]["closing_cents"] > 0
    assert theirs[0]["closing_cents"] == 0


def test_the_balance_can_be_split_per_funder(database: Database, seeded: None) -> None:
    an_invoice(database)

    rows = debt_movement.balances_by_funder(database, as_of=date(2026, 4, 1))

    assert [(row.funder_reference, row.balance_cents) for row in rows] == [("FUN-001", 2400)]


def test_the_funder_balances_add_up_to_the_ledger_closing_figure(
    database: Database, seeded: None
) -> None:
    number = an_invoice(database)
    payments.record_payment(
        database,
        CLOCK,
        number=number,
        amount_cents=900,
        received_on=date(2026, 3, 20),
        method=PaymentMethod.BANK_TRANSFER,
        actor="billing",
    )

    months = debt_movement.debt_movement(database, start=date(2026, 1, 1), end=date(2026, 12, 31))
    funders = debt_movement.balances_by_funder(database, as_of=date(2027, 1, 1))

    assert sum(row.balance_cents for row in funders) == months[-1].closing_cents


def test_a_settled_funder_is_not_a_line(database: Database, seeded: None) -> None:
    number = an_invoice(database)
    payments.record_payment(
        database,
        CLOCK,
        number=number,
        amount_cents=2400,
        received_on=date(2026, 3, 20),
        method=PaymentMethod.BANK_TRANSFER,
        actor="billing",
    )

    rows = debt_movement.balances_by_funder(database, as_of=date(2026, 4, 1))

    assert rows == []


def test_the_command_splits_the_balance(capsys: pytest.CaptureFixture[str], desk: str) -> None:
    seed(capsys)
    a_completed_visit(capsys)
    an_issued_invoice(capsys)

    rows = json_ok(
        capsys,
        "report",
        "debt-movement",
        "--from",
        "2026-01-01",
        "--to",
        "2026-12-31",
        "--by-funder",
    )

    assert len(rows) == 1
    assert rows[0]["funder"] == "FUN-001"
    assert rows[0]["balance_cents"] == 2400


def test_the_funder_balances_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)
    a_completed_visit(capsys)
    an_issued_invoice(capsys)

    status, out, _ = run(
        capsys,
        "report",
        "debt-movement",
        "--from",
        "2026-01-01",
        "--to",
        "2026-12-31",
        "--by-funder",
        "--csv",
    )

    rows = [line.split(",") for line in out.strip().splitlines()]
    assert status == 0
    assert rows[0] == ["funder", "balance"]
    assert rows[1] == ["FUN-001", "24.00"]
