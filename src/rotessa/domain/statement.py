"""A funder's statement: what was claimed, what was credited, what was paid.

The agency's own balance is a single number per invoice, but a funder's finance
team asks a different question: over this quarter, what did you invoice us,
what did you credit, what did we pay, and what do we still owe. That is a
running account, and it has to start from a real opening balance rather than
from zero, or every statement after the first one lies.

Rows are ordered by the day they happened, and on one day the order is fixed:
claims first, then credits, then money received. That is the order in which the
numbers make sense to read, and it is stable between runs.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.domain.parties import require_funder
from rotessa.errors import InputError
from rotessa.specs.enums import InvoiceState
from rotessa.store import billing as billing_store
from rotessa.store import billing_reports
from rotessa.store import credits as credit_store
from rotessa.store import disputes as dispute_store
from rotessa.store import payments as payment_store
from rotessa.store import refunds as refund_store
from rotessa.store.database import Database

KIND_INVOICE = "invoice"
KIND_CREDIT = "credit"
KIND_PAYMENT = "payment"
KIND_REFUND = "refund"
KIND_VOID = "void"
_ORDER = {KIND_INVOICE: 0, KIND_CREDIT: 1, KIND_PAYMENT: 2, KIND_REFUND: 3, KIND_VOID: 4}


@dataclass(frozen=True, slots=True)
class StatementLine:
    """One movement on a funder's account."""

    on: date
    kind: str
    reference: str
    detail: str
    amount_cents: int
    balance_cents: int


@dataclass(frozen=True, slots=True)
class Statement:
    """A funder's account over a period, with the balance it started from."""

    funder_reference: str
    funder_name: str
    period_start: date
    period_end: date
    opening_cents: int
    lines: tuple[StatementLine, ...]
    #: Money the funder is holding back on an argument. It is not a movement:
    #: nothing was conceded and nothing was paid, so the balance is unchanged.
    #: It is reported beside the balance because a finance team reading the
    #: statement asks which part of it is waiting on them.
    in_query_cents: int = 0

    @property
    def closing_cents(self) -> int:
        return self.lines[-1].balance_cents if self.lines else self.opening_cents

    @property
    def invoiced_cents(self) -> int:
        return sum(line.amount_cents for line in self.lines if line.kind == KIND_INVOICE)

    @property
    def credited_cents(self) -> int:
        return -sum(line.amount_cents for line in self.lines if line.kind == KIND_CREDIT)

    @property
    def paid_cents(self) -> int:
        return -sum(line.amount_cents for line in self.lines if line.kind == KIND_PAYMENT)

    @property
    def refunded_cents(self) -> int:
        return sum(line.amount_cents for line in self.lines if line.kind == KIND_REFUND)

    @property
    def voided_cents(self) -> int:
        """What was withdrawn, as a positive figure."""
        return -sum(line.amount_cents for line in self.lines if line.kind == KIND_VOID)


def _movements(database: Database, funder_id: str) -> list[tuple[date, str, str, str, int]]:
    """Every dated movement on a funder's account, oldest first."""
    movements: list[tuple[date, str, str, str, int]] = []
    for invoice in billing_reports.invoices_for_funder(database, funder_id):
        if invoice.issued_on is None:
            continue
        movements.append(
            (
                # The claim belongs to the period it covers, not to the morning it was typed:
                # a March invoice issued in April is still March's money, and a statement for
                # March that hides it reads as if nothing was billed.
                invoice.period_end,
                KIND_INVOICE,
                invoice.number,
                f"{invoice.period_start.isoformat()}..{invoice.period_end.isoformat()}",
                invoice.total_cents,
            )
        )
        for note in credit_store.for_invoice(database, invoice.id):
            movements.append(
                (note.issued_on, KIND_CREDIT, invoice.number, note.reason, -note.amount_cents)
            )
        for refund in refund_store.for_invoice(database, invoice.id):
            # Money sent back puts the debt on the account again, so it reads as a claim
            # rather than as a payment: the funder's balance grows by what was returned.
            movements.append(
                (
                    refund.refunded_on,
                    KIND_REFUND,
                    invoice.number,
                    refund.reason,
                    refund.amount_cents,
                )
            )
        for payment in payment_store.payments_for(database, invoice.id):
            detail = payment.reference or str(payment.method)
            movements.append(
                (payment.received_on, KIND_PAYMENT, invoice.number, detail, -payment.amount_cents)
            )
        if invoice.state is InvoiceState.VOID:
            # A withdrawn invoice is a movement, not a gap: the claim it made and
            # the reversal have to sit in the same account, or the statement
            # silently forgets that the invoice was ever raised.
            movements.append(
                (
                    invoice.issued_on,
                    KIND_VOID,
                    invoice.number,
                    "invoice voided",
                    -invoice.total_cents,
                )
            )
    movements.sort(key=lambda item: (item[0], _ORDER[item[1]], item[2]))
    return movements


def for_funder(database: Database, *, funder_reference: str, start: date, end: date) -> Statement:
    """Build the statement for one funder over a period."""
    if end < start:
        raise InputError(
            "the statement period ends before it starts",
            context={"start": start.isoformat(), "end": end.isoformat()},
        )
    funder = require_funder(database, funder_reference)
    opening = sum(amount for on, _, _, _, amount in _movements(database, funder.id) if on < start)
    balance = opening
    lines: list[StatementLine] = []
    for on, kind, reference, detail, amount in _movements(database, funder.id):
        if not start <= on <= end:
            continue
        balance += amount
        lines.append(
            StatementLine(
                on=on,
                kind=kind,
                reference=reference,
                detail=detail,
                amount_cents=amount,
                balance_cents=balance,
            )
        )
    in_query = 0
    for invoice in billing_store.list_invoices(database, funder_id=funder.id):
        for dispute in dispute_store.for_invoice(database, invoice.id):
            if dispute.resolved_on is None and start <= dispute.opened_on <= end:
                in_query += dispute.amount_cents
    return Statement(
        funder_reference=funder.reference,
        funder_name=funder.name,
        period_start=start,
        period_end=end,
        opening_cents=opening,
        lines=tuple(lines),
        in_query_cents=in_query,
    )
