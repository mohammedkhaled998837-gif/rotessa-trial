"""A funder's statement: claims, credits and payments, with a real opening balance."""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import billing, payments, statement
from rotessa.errors import InputError
from rotessa.store.database import Database
from tests.cli_harness import a_completed_visit, an_issued_invoice, json_ok, run, seed
from tests.factories import a_visit

SEED_CAP = None

CLOCK = FrozenClock(datetime(2026, 4, 20, 18, 0, tzinfo=timezone.utc))
MONDAY = date(2026, 3, 2)


def account(
    database: Database, *, start: date = MONDAY, end: date | None = None
) -> statement.Statement:
    """The funder's statement over a period, March by default."""
    return statement.for_funder(
        database,
        funder_reference="FUN-001",
        start=start,
        end=end or MONDAY + timedelta(days=30),
    )


@pytest.fixture
def invoice_number(database: Database, seeded: None) -> str:
    """One issued invoice for an hour of care, 24.00."""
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


def test_an_untouched_period_opens_and_closes_at_zero(database: Database, seeded: None) -> None:
    found = account(database)
    assert found.opening_cents == 0
    assert found.closing_cents == 0
    assert found.lines == ()


def test_the_statement_reads_claim_then_credit_then_payment(
    database: Database, invoice_number: str
) -> None:
    payments.credit_invoice(
        database,
        CLOCK,
        number=invoice_number,
        amount_cents=600,
        reason="short visit",
        actor="billing",
        issued_on=date(2026, 3, 10),
    )
    payments.record_payment(
        database,
        CLOCK,
        number=invoice_number,
        amount_cents=1_800,
        actor="billing",
        received_on=date(2026, 3, 20),
    )
    found = account(database)
    assert [line.kind for line in found.lines] == ["invoice", "credit", "payment"]
    assert [line.amount_cents for line in found.lines] == [2_400, -600, -1_800]
    assert found.lines[-1].balance_cents == 0
    assert found.invoiced_cents == 2_400
    assert found.credited_cents == 600
    assert found.paid_cents == 1_800


def test_a_later_period_opens_from_what_was_left(database: Database, invoice_number: str) -> None:
    payments.record_payment(
        database,
        CLOCK,
        number=invoice_number,
        amount_cents=1_000,
        actor="billing",
        received_on=date(2026, 3, 20),
    )
    found = account(database, start=date(2026, 4, 1), end=date(2026, 4, 30))
    assert found.opening_cents == 1_400
    assert found.closing_cents == 1_400
    assert found.lines == ()


def test_a_statement_refuses_a_backwards_period(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        statement.for_funder(
            database, funder_reference="FUN-001", start=date(2026, 4, 5), end=date(2026, 4, 1)
        )


def test_a_statement_refuses_an_unknown_funder(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        statement.for_funder(
            database, funder_reference="FUN-404", start=MONDAY, end=MONDAY + timedelta(days=7)
        )


def test_a_voided_invoice_nets_to_zero_on_the_statement(
    database: Database, invoice_number: str
) -> None:
    payments.void_invoice(database, CLOCK, number=invoice_number, actor="billing", reason="wrong")
    found = account(database)

    assert [line.kind for line in found.lines] == ["invoice"]
    assert found.closing_cents == 2400
    found = account(database, end=date(2026, 4, 30))
    assert found.lines[-1].on == date(2026, 4, 20)
    # The claim and its reversal both sit in the account: a withdrawn invoice is
    # something that happened, and a statement that forgets it cannot be audited.
    assert [line.kind for line in found.lines] == ["invoice", "void"]
    assert found.closing_cents == 0
    assert found.invoiced_cents == found.voided_cents > 0


# The invoice's own history, which is the statement narrowed to one document.


def an_invoice_with_a_history(capsys: pytest.CaptureFixture[str]) -> str:
    """An issued invoice that was credited, part paid and part written off."""
    seed(capsys)
    a_completed_visit(capsys)
    number = an_issued_invoice(capsys)
    run(
        capsys,
        "invoice",
        "credit",
        number,
        "--amount",
        "2.00",
        "--reason",
        "one visit cancelled",
        "--on",
        "2026-03-15",
    )
    run(capsys, "invoice", "pay", number, "--amount", "10.00", "--on", "2026-03-20")
    run(
        capsys,
        "invoice",
        "write-off",
        number,
        "--amount",
        "4.00",
        "--reason",
        "not pursued",
        "--on",
        "2026-03-25",
    )
    return number


def test_the_history_starts_with_the_claim_itself(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    number = an_invoice_with_a_history(capsys)

    history = json_ok(capsys, "invoice", "history", number)

    assert history[0]["kind"] == "issued"
    assert history[0]["amount_cents"] == 2400
    assert history[0]["balance_cents"] == 2400


def test_every_movement_lands_in_the_order_it_happened(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    number = an_invoice_with_a_history(capsys)

    history = json_ok(capsys, "invoice", "history", number)

    assert [line["kind"] for line in history] == ["issued", "credit", "payment", "written_off"]
    assert [line["balance_cents"] for line in history] == [2400, 2200, 1200, 800]


def test_the_last_balance_is_what_the_invoice_still_owes(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    number = an_invoice_with_a_history(capsys)

    history = json_ok(capsys, "invoice", "history", number)
    shown = json_ok(capsys, "invoice", "show", number)

    assert history[-1]["balance_cents"] == shown["due_cents"]


def test_a_refund_puts_the_money_back_on_the_balance(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)
    a_completed_visit(capsys)
    number = an_issued_invoice(capsys)
    run(capsys, "invoice", "pay", number, "--amount", "24.00", "--on", "2026-03-20")
    run(capsys, "invoice", "refund", number, "--amount", "5.00", "--reason", "overpaid")

    history = json_ok(capsys, "invoice", "history", number)

    assert [line["kind"] for line in history] == ["issued", "payment", "refund"]
    assert history[-1]["balance_cents"] == 500


def test_a_draft_has_no_history_yet(capsys: pytest.CaptureFixture[str], desk: str) -> None:
    seed(capsys)
    a_completed_visit(capsys)
    draft = json_ok(
        capsys,
        "invoice",
        "build",
        "--funder",
        "FUN-001",
        "--from",
        "2026-03-01",
        "--to",
        "2026-03-31",
    )

    history = json_ok(capsys, "invoice", "history", draft["number"])

    assert history == []


def test_the_history_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    number = an_invoice_with_a_history(capsys)

    status, out, _ = run(capsys, "invoice", "history", number, "--csv")

    rows = [line.split(",") for line in out.strip().splitlines()]
    assert status == 0
    assert rows[0] == ["on", "kind", "description", "amount", "balance"]
    assert all(len(row) == 5 for row in rows)
    assert rows[1][1] == "issued"
    assert rows[1][3] == "24.00"


def test_a_number_nobody_has_is_refused(capsys: pytest.CaptureFixture[str], desk: str) -> None:
    seed(capsys)

    status, _, err = run(capsys, "invoice", "history", "INV-2026-09999")

    assert status != 0
    assert "no invoice with that number" in err
