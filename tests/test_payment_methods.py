"""How the money actually arrives.

A payment is counted by the way it was made, so a funder that switched route shows up here
before it shows up in a reconciliation.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import payment_methods
from rotessa.errors import InputError
from rotessa.specs.enums import InvoiceState, PaymentMethod
from rotessa.store import billing as billing_store
from rotessa.store import payments as payment_store
from rotessa.store.database import Database
from rotessa.store.records import Invoice, Payment
from tests.cli_harness import json_ok, run, seed
from tests.factories import FUNDER_ID

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))


def an_invoice(database: Database) -> str:
    """One issued invoice to hang payments on."""
    billing_store.insert_invoice(
        database,
        Invoice(
            id="inv_1",
            number="INV-0001",
            funder_id=FUNDER_ID,
            period_start=date(2026, 3, 1),
            period_end=date(2026, 3, 15),
            state=InvoiceState.ISSUED,
            issued_on=date(2026, 3, 15),
            due_on=date(2026, 4, 14),
            minutes_billed=600,
            subtotal_cents=24_000,
            tax_cents=0,
            total_cents=24_000,
            credited_cents=0,
            retained_cents=0,
            created_at=CLOCK.now(),
            updated_at=CLOCK.now(),
        ),
    )
    return "inv_1"


def a_payment(database: Database, *, amount_cents: int, method: PaymentMethod, key: str) -> None:
    """One receipt."""
    payment_store.record_payment(
        database,
        Payment(
            id=f"pay_{key}",
            invoice_id=an_invoice(database) if key == "1" else "inv_1",
            amount_cents=amount_cents,
            received_on=date(2026, 3, 20),
            method=method,
            reference=None,
            actor="manager",
            created_at=CLOCK.now(),
        ),
    )


def test_the_methods_are_added_up(database: Database, seeded: None) -> None:
    a_payment(database, amount_cents=12_000, method=PaymentMethod.BANK_TRANSFER, key="1")
    a_payment(database, amount_cents=4_000, method=PaymentMethod.CHEQUE, key="2")

    mix = payment_methods.payment_methods(database, start=date(2026, 3, 1), end=date(2026, 3, 31))

    assert [(row.method, row.payments, row.amount_cents) for row in mix.methods] == [
        ("bank_transfer", 1, 12_000),
        ("cheque", 1, 4_000),
    ]
    assert mix.amount_cents == 16_000
    assert mix.share_bp(mix.methods[0]) == 7_500


def test_a_window_with_no_money_reads_as_empty(database: Database, seeded: None) -> None:
    mix = payment_methods.payment_methods(database, start=date(2026, 1, 1), end=date(2026, 1, 31))

    assert mix.methods == ()
    assert mix.amount_cents == 0


def test_a_payment_outside_the_window_is_left_out(database: Database, seeded: None) -> None:
    a_payment(database, amount_cents=12_000, method=PaymentMethod.CARD, key="1")

    mix = payment_methods.payment_methods(database, start=date(2026, 4, 1), end=date(2026, 4, 30))

    assert mix.methods == ()


def test_a_backwards_window_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        payment_methods.payment_methods(database, start=date(2026, 4, 1), end=date(2026, 3, 1))


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(
        capsys, "report", "payment-methods", "--from", "2026-03-01", "--to", "2026-03-31"
    )

    assert rows == []


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys, "report", "payment-methods", "--from", "2026-03-01", "--to", "2026-03-31", "--csv"
    )

    assert status == 0
    assert out.splitlines() == ["method,payments,amount_cents,share_bp"]
