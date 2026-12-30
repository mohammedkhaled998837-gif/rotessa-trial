"""Money going back to a funder, and the rule that decides how much may go.

A refund is not a credit and not a void: the claim was right, the money arrived,
and it went back. That is why it is bounded by what the agency is holding rather
than by what the invoice claims, and why a refund re-opens the balance: money
that was returned is money the funder still owes.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.clock import Clock
from rotessa.domain.journal import journal
from rotessa.domain.timeline import refuse_future
from rotessa.errors import InputError, RuleError
from rotessa.ids import new_id
from rotessa.specs.enums import InvoiceState
from rotessa.store import billing as billing_store
from rotessa.store import refunds as refund_store
from rotessa.store.coerce import store_instant
from rotessa.store.database import Database
from rotessa.store.records import Refund


@dataclass(frozen=True, slots=True)
class RefundLine:
    """One refund, as a period report shows it."""

    invoice_number: str
    funder_reference: str
    refunded_on: date
    amount_cents: int
    reason: str
    created_by: str


def refund(
    database: Database,
    clock: Clock,
    *,
    number: str,
    amount_cents: int,
    reason: str,
    actor: str,
    refunded_on: date | None = None,
) -> Refund:
    """Send money back to a funder, and say why.

    The amount may not exceed the money received and not already returned: a
    refund of money that never arrived is a payment in disguise, and the invoice
    it leaves behind would claim a debt nobody owes. It needs a reason for the
    same reason a write-off does: somebody will be asked why the money went back.
    """
    if amount_cents <= 0:
        raise InputError(
            "a refund must be greater than zero",
            context={"field": "amount", "value": str(amount_cents)},
        )
    if not reason.strip():
        raise InputError("a refund needs a reason", hint="pass --reason")
    day = refunded_on or clock.today()
    refuse_future(
        day,
        today=clock.today(),
        field="refunded_on",
        message="a refund cannot be dated in the future",
    )
    invoice = billing_store.find_invoice(database, number)
    if invoice is None:
        raise InputError("no invoice with that number", context={"number": number})
    if invoice.state in (InvoiceState.DRAFT, InvoiceState.VOID):
        raise RuleError(
            f"invoice {invoice.number} is {invoice.state}",
            hint="only an invoice that was asked for can have money returned against it",
            context={"number": invoice.number},
        )
    refundable = refund_store.refundable(database, invoice.id)
    if refundable == 0:
        raise RuleError(
            "no money is being held on that invoice",
            hint="a refund returns money received; nothing has been received here",
            context={"number": invoice.number},
        )
    if amount_cents > refundable:
        raise RuleError(
            "the refund is larger than the money held",
            hint=f"{refundable} cents may still be sent back on {invoice.number}",
            context={"number": invoice.number, "refundable_cents": refundable},
        )
    with database.transaction():
        now = clock.now()
        record = Refund(
            id=new_id("ref", instant=now),
            invoice_id=invoice.id,
            amount_cents=amount_cents,
            reason=reason.strip(),
            refunded_on=day,
            created_at=now,
            created_by=actor,
        )
        refund_store.insert(database, record)
        # The refund re-opens the balance, so an invoice that was paid is part
        # paid again: the money is owed because it went back.
        if refund_store.balance_after_refund(database, invoice.id) > 0:
            billing_store.update_invoice(
                database,
                invoice.id,
                {"state": str(InvoiceState.PART_PAID), "updated_at": store_instant(now)},
            )
        journal(
            database,
            clock,
            actor,
            action="invoice.refund",
            entity="invoice",
            entity_id=invoice.id,
            detail={
                "number": invoice.number,
                "amount_cents": amount_cents,
                "reason": reason.strip(),
            },
        )
    return record


def refunds_for(database: Database, number: str) -> list[Refund]:
    """Every refund sent back on one invoice, oldest first."""
    invoice = billing_store.find_invoice(database, number)
    if invoice is None:
        raise InputError("no invoice with that number", context={"number": number})
    return refund_store.for_invoice(database, invoice.id)


def refunds_in_period(database: Database, *, start: date, end: date) -> list[RefundLine]:
    """Every refund sent in a window, oldest first, with the funder it went to."""
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    return [
        RefundLine(
            invoice_number=str(row["number"]),
            funder_reference=str(row["funder"]),
            refunded_on=date.fromisoformat(str(row["refunded_on"])),
            amount_cents=int(str(row["amount_cents"])),
            reason=str(row["reason"]),
            created_by=str(row["created_by"]),
        )
        for row in refund_store.between_with_invoice(database, start=start, end=end)
    ]
