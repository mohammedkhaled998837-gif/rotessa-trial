"""One invoice's own history: everything that changed what it asks for, in order.

An invoice is read twice in its life. The first time is to see what is owed now,
which is what ``invoice show`` answers. The second is months later, when somebody
asks why the figure moved: the funder queried a line, a credit was agreed, two
payments arrived, part of it was written off. That is a list of dated movements with
a balance after each one, and it has to end where the invoice now stands or the
history is not worth reading.

A chase is not a movement: it asks for money rather than changing the claim, so it
belongs with the reminders and not here. A dispute is not one either, for the same
reason it stays out of the debt ledger: it holds money without changing the claim.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.errors import InputError
from rotessa.store import billing as billing_store
from rotessa.store import credits as credit_store
from rotessa.store import parties as party_store
from rotessa.store import payments as payment_store
from rotessa.store import refunds as refund_store
from rotessa.store import write_offs as write_off_store
from rotessa.store.database import Database

KIND_ISSUED = "issued"
KIND_CREDIT = "credit"
KIND_PAYMENT = "payment"
KIND_REFUND = "refund"
KIND_WRITTEN_OFF = "written_off"

#: The order movements keep when they fall on the same day: the claim first, then
#: what reduced it, then what gave money back, then the decision to stop asking.
_ORDER = {
    KIND_ISSUED: 0,
    KIND_CREDIT: 1,
    KIND_PAYMENT: 2,
    KIND_REFUND: 3,
    KIND_WRITTEN_OFF: 4,
}


@dataclass(frozen=True, slots=True)
class HistoryLine:
    """One movement on an invoice, with the balance it left behind."""

    on: date
    kind: str
    description: str
    amount_cents: int
    balance_cents: int


def _payment_description(method: object, reference: str | None) -> str:
    described = str(method).replace("_", " ")
    return f"{described} ({reference})" if reference else described


def invoice_history(database: Database, number: str) -> list[HistoryLine]:
    """Every movement on one invoice, oldest first, with the balance after each.

    A draft has no history: nothing has been asked for yet, so there is nothing to
    explain. An invoice that has been issued starts with the claim itself, which is
    the figure every later movement is measured against.
    """
    invoice = billing_store.find_invoice(database, number)
    if invoice is None:
        raise InputError("no invoice with that number", context={"number": number})
    if invoice.issued_on is None:
        return []
    funder = party_store.get_funder(database, invoice.funder_id)
    movements: list[tuple[date, int, str, str, int]] = [
        (
            invoice.issued_on,
            _ORDER[KIND_ISSUED],
            KIND_ISSUED,
            f"issued to {funder.reference}",
            invoice.total_cents,
        )
    ]
    for note in credit_store.for_invoice(database, invoice.id):
        movements.append(
            (
                note.issued_on,
                _ORDER[KIND_CREDIT],
                KIND_CREDIT,
                note.reason,
                -note.amount_cents,
            )
        )
    for payment in payment_store.payments_for(database, invoice.id):
        movements.append(
            (
                payment.received_on,
                _ORDER[KIND_PAYMENT],
                KIND_PAYMENT,
                _payment_description(payment.method, payment.reference),
                -payment.amount_cents,
            )
        )
    for refund in refund_store.for_invoice(database, invoice.id):
        movements.append(
            (
                refund.refunded_on,
                _ORDER[KIND_REFUND],
                KIND_REFUND,
                refund.reason,
                refund.amount_cents,
            )
        )
    for write_off in write_off_store.for_invoice(database, invoice.id):
        movements.append(
            (
                write_off.written_off_on,
                _ORDER[KIND_WRITTEN_OFF],
                KIND_WRITTEN_OFF,
                write_off.reason,
                -write_off.amount_cents,
            )
        )
    running = 0
    lines: list[HistoryLine] = []
    for on, _order, kind, description, amount in sorted(movements):
        running += amount
        lines.append(
            HistoryLine(
                on=on,
                kind=kind,
                description=description,
                amount_cents=amount,
                balance_cents=running,
            )
        )
    return lines
