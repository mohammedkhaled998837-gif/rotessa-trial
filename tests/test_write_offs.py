"""Writing a balance off: what it may not exceed, and what it leaves behind.

A write-off is the third answer to a balance, beside a credit and a void, and the
tests here hold the three things that make it safe: it may not take more than is
still owed, it needs a reason, and clearing the balance exactly leaves an
invoice that reads as given up on rather than paid.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import billing, money_reports, write_offs
from rotessa.errors import InputError, RuleError
from rotessa.specs.enums import InvoiceState
from rotessa.store import billing as billing_store
from rotessa.store.database import Database
from tests.cli_harness import a_completed_visit, an_issued_invoice, json_ok, run, seed
from tests.factories import a_visit

CLOCK = FrozenClock(datetime(2026, 4, 20, 18, 0, tzinfo=timezone.utc))
MONDAY = date(2026, 3, 2)
ISSUED_ON = date(2026, 3, 9)


@pytest.fixture
def invoice_number(database: Database, seeded: None) -> str:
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
        database, CLOCK, number=invoice.number, actor="billing", issued_on=ISSUED_ON
    )
    return invoice.number


def due_of(database: Database, number: str) -> int:
    invoice = billing_store.find_invoice(database, number)
    assert invoice is not None
    return billing_store.outstanding(database, invoice.id)


def test_a_partial_write_off_reduces_the_due_and_leaves_the_state(
    database: Database, invoice_number: str
) -> None:
    invoice = write_offs.write_off(
        database, CLOCK, number=invoice_number, amount_cents=400, reason="rounding", actor="sam"
    )

    assert due_of(database, invoice_number) == 2000
    assert invoice.state is InvoiceState.ISSUED


def test_clearing_the_balance_moves_the_invoice_to_written_off(
    database: Database, invoice_number: str
) -> None:
    invoice = write_offs.write_off(
        database,
        CLOCK,
        number=invoice_number,
        amount_cents=2400,
        reason="client left, balance not pursued",
        actor="sam",
    )

    assert invoice.state is InvoiceState.WRITTEN_OFF
    assert due_of(database, invoice_number) == 0


def test_a_written_off_invoice_is_not_reported_as_late(
    database: Database, invoice_number: str
) -> None:
    write_offs.write_off(
        database, CLOCK, number=invoice_number, amount_cents=2400, reason="not pursued", actor="sam"
    )

    buckets = money_reports.ageing(database, as_of=date(2026, 5, 1))

    assert [bucket.due_cents for bucket in buckets] == [0, 0, 0, 0]


def test_a_write_off_larger_than_the_balance_is_refused(
    database: Database, invoice_number: str
) -> None:
    with pytest.raises(RuleError) as caught:
        write_offs.write_off(
            database,
            CLOCK,
            number=invoice_number,
            amount_cents=2401,
            reason="too much",
            actor="sam",
        )

    assert "larger than the amount owed" in str(caught.value)


@pytest.mark.parametrize("amount", [0, -1])
def test_a_write_off_has_to_be_a_positive_amount(
    database: Database, invoice_number: str, amount: int
) -> None:
    with pytest.raises(InputError):
        write_offs.write_off(
            database, CLOCK, number=invoice_number, amount_cents=amount, reason="x", actor="sam"
        )


def test_a_write_off_needs_a_reason(database: Database, invoice_number: str) -> None:
    with pytest.raises(InputError) as caught:
        write_offs.write_off(
            database, CLOCK, number=invoice_number, amount_cents=100, reason="  ", actor="sam"
        )

    assert "needs a reason" in str(caught.value)


def test_a_draft_cannot_be_written_off(database: Database, seeded: None) -> None:
    a_visit(database, CLOCK.now(), day_on=MONDAY, minutes=60)
    draft = billing.build_invoice(
        database,
        CLOCK,
        funder_reference="FUN-001",
        period_start=MONDAY,
        period_end=MONDAY + timedelta(days=6),
        actor="billing",
    )

    with pytest.raises(RuleError) as caught:
        write_offs.write_off(
            database, CLOCK, number=draft.number, amount_cents=100, reason="x", actor="sam"
        )

    assert "is draft" in str(caught.value)


def test_a_settled_invoice_has_nothing_left_to_write_off(
    database: Database, invoice_number: str
) -> None:
    write_offs.write_off(
        database, CLOCK, number=invoice_number, amount_cents=2400, reason="not pursued", actor="sam"
    )

    with pytest.raises(RuleError) as caught:
        write_offs.write_off(
            database, CLOCK, number=invoice_number, amount_cents=100, reason="again", actor="sam"
        )

    assert "nothing left to write off" in str(caught.value)


def test_write_offs_are_listed_with_their_reasons(database: Database, invoice_number: str) -> None:
    write_offs.write_off(
        database, CLOCK, number=invoice_number, amount_cents=400, reason="rounding", actor="sam"
    )
    write_offs.write_off(
        database, CLOCK, number=invoice_number, amount_cents=200, reason="goodwill", actor="sam"
    )

    written = write_offs.write_offs_for(database, invoice_number)

    assert [write_off.reason for write_off in written] == ["rounding", "goodwill"]
    assert sum(write_off.amount_cents for write_off in written) == 600


def test_the_command_writes_off_and_lists_what_it_did(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)
    a_completed_visit(capsys)
    number = an_issued_invoice(capsys)

    status, out, _ = run(
        capsys, "invoice", "write-off", number, "--amount", "4.00", "--reason", "rounding"
    )
    assert status == 0
    assert "INV-" in out
    assert json_ok(capsys, "invoice", "show", number)["due_cents"] == 2000
    listed = json_ok(capsys, "invoice", "write-offs", number)
    assert listed[0]["amount_cents"] == 400
    assert listed[0]["reason"] == "rounding"


def test_the_period_report_names_the_funder_and_the_reason(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)
    a_completed_visit(capsys)
    number = an_issued_invoice(capsys)
    run(
        capsys,
        "invoice",
        "write-off",
        number,
        "--amount",
        "4.00",
        "--reason",
        "rounding",
        "--on",
        "2026-03-10",
    )

    rows = json_ok(capsys, "report", "write-offs", "--from", "2026-03-01", "--to", "2026-03-31")

    assert [row["invoice"] for row in rows] == [number]
    assert rows[0]["funder"] == "FUN-001"
    assert rows[0]["amount_cents"] == 400
    assert rows[0]["reason"] == "rounding"


def test_the_period_report_is_empty_when_nothing_was_written_off(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)
    a_completed_visit(capsys)
    an_issued_invoice(capsys)

    status, out, _ = run(
        capsys, "report", "write-offs", "--from", "2026-03-01", "--to", "2026-03-31"
    )

    assert status == 0
    assert "No balances were written off" in out


def test_the_write_offs_can_be_added_up_by_reason(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)
    a_completed_visit(capsys)
    first = an_issued_invoice(capsys)
    run(
        capsys,
        "invoice",
        "write-off",
        first,
        "--amount",
        "4.00",
        "--reason",
        "not pursued",
        "--on",
        "2026-03-20",
    )

    rows = json_ok(
        capsys, "report", "write-offs", "--from", "2026-03-01", "--to", "2026-03-31", "--by-reason"
    )

    assert len(rows) == 1
    assert rows[0]["reason"] == "not pursued"
    assert rows[0]["lines"] == 1
    assert rows[0]["amount_cents"] == 400


def test_two_spellings_of_one_reason_are_one_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)
    a_completed_visit(capsys)
    first = an_issued_invoice(capsys)
    run(
        capsys,
        "invoice",
        "write-off",
        first,
        "--amount",
        "4.00",
        "--reason",
        "Not pursued",
        "--on",
        "2026-03-20",
    )
    run(
        capsys,
        "invoice",
        "write-off",
        first,
        "--amount",
        "2.00",
        "--reason",
        "not pursued",
        "--on",
        "2026-03-21",
    )

    rows = json_ok(
        capsys, "report", "write-offs", "--from", "2026-03-01", "--to", "2026-03-31", "--by-reason"
    )

    assert len(rows) == 1
    assert rows[0]["lines"] == 2
    assert rows[0]["amount_cents"] == 600


def test_the_reasons_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)
    a_completed_visit(capsys)
    first = an_issued_invoice(capsys)
    run(
        capsys,
        "invoice",
        "write-off",
        first,
        "--amount",
        "4.00",
        "--reason",
        "not pursued",
        "--on",
        "2026-03-20",
    )

    status, out, _ = run(
        capsys,
        "report",
        "write-offs",
        "--from",
        "2026-03-01",
        "--to",
        "2026-03-31",
        "--by-reason",
        "--csv",
    )

    rows = [line.split(",") for line in out.strip().splitlines()]
    assert status == 0
    assert rows[0] == ["reason", "lines", "amount"]
    assert rows[1] == ["not pursued", "1", "4.00"]


def test_the_write_offs_can_be_added_up_per_funder(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)
    a_completed_visit(capsys)
    number = an_issued_invoice(capsys)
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
        "2026-03-20",
    )

    rows = json_ok(
        capsys, "report", "write-offs", "--from", "2026-03-01", "--to", "2026-03-31", "--by-funder"
    )

    assert len(rows) == 1
    assert rows[0]["funder"] == "FUN-001"
    assert rows[0]["amount_cents"] == 400


def test_the_write_offs_can_be_grouped_by_month(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)
    a_completed_visit(capsys)
    number = an_issued_invoice(capsys)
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
        "2026-03-20",
    )

    rows = json_ok(
        capsys, "report", "write-offs", "--from", "2026-03-01", "--to", "2026-04-30", "--by-month"
    )

    assert [row["month"] for row in rows] == ["2026-03"]
    assert rows[0]["amount_cents"] == 400


def test_the_write_off_months_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)
    a_completed_visit(capsys)
    number = an_issued_invoice(capsys)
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
        "2026-03-20",
    )

    status, out, _ = run(
        capsys,
        "report",
        "write-offs",
        "--from",
        "2026-03-01",
        "--to",
        "2026-03-31",
        "--by-month",
        "--csv",
    )

    rows = [line.split(",") for line in out.strip().splitlines()]
    assert status == 0
    assert rows[0] == ["month", "lines", "amount"]
    assert rows[1] == ["2026-03", "1", "4.00"]
