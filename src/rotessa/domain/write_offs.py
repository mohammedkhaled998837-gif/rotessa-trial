"""Giving up on a balance: the rule, kept beside the money it decides about.

It lives in its own module because it is a third answer beside a credit note and
a void, and because the invoice file had reached the size this repository allows
a file to reach.
"""

from __future__ import annotations

from datetime import date

from rotessa.clock import Clock
from rotessa.domain.journal import journal
from rotessa.domain.payments import _issued_invoice
from rotessa.domain.timeline import refuse_future
from rotessa.errors import InputError, RuleError
from rotessa.ids import new_id
from rotessa.money import format_cents
from rotessa.specs.enums import InvoiceState
from rotessa.specs.transitions import INVOICE_MOVES, require_transition
from rotessa.store import billing as billing_store
from rotessa.store import write_offs as write_off_store
from rotessa.store.coerce import store_instant
from rotessa.store.database import Database
from rotessa.store.records import Invoice, WriteOff


def write_off(
    database: Database,
    clock: Clock,
    *,
    number: str,
    amount_cents: int,
    reason: str,
    actor: str,
    written_off_on: date | None = None,
) -> Invoice:
    """Give up on collecting a balance, and say why.

    A write-off is neither a credit nor a void: the claim was right, and the
    agency has decided not to pursue the rest. The amount may not exceed what is
    still owed, and clearing the balance exactly moves the invoice to its own
    state, because an invoice nobody paid should not read as paid.
    """
    if amount_cents <= 0:
        raise InputError(
            "a write-off must be greater than zero",
            context={"field": "amount", "value": str(amount_cents)},
        )
    if not reason.strip():
        raise InputError("a write-off needs a reason", hint="pass --reason")
    invoice = _issued_invoice(database, number, action="write-off")
    refuse_future(
        written_off_on or clock.today(),
        today=clock.today(),
        field="written_off_on",
        message="a write-off cannot be dated in the future",
    )
    outstanding = billing_store.outstanding(database, invoice.id)
    if outstanding == 0:
        raise RuleError(
            "there is nothing left to write off on that invoice",
            hint="nothing is outstanding, so there is no balance to give up on",
            context={"number": invoice.number},
        )
    if amount_cents > outstanding:
        raise RuleError(
            "the write-off is larger than the amount owed",
            hint=f"{format_cents(outstanding)} is outstanding on {invoice.number}",
            context={"number": invoice.number, "outstanding_cents": outstanding},
        )
    clears = amount_cents == outstanding
    with database.transaction():
        now = clock.now()
        write_off_store.insert(
            database,
            WriteOff(
                id=new_id("wro", instant=now),
                invoice_id=invoice.id,
                amount_cents=amount_cents,
                reason=reason.strip(),
                written_off_on=written_off_on or clock.today(),
                created_at=now,
                created_by=actor,
            ),
        )
        if clears:
            require_transition(
                invoice.state, InvoiceState.WRITTEN_OFF, INVOICE_MOVES, entity="invoice"
            )
            billing_store.update_invoice(
                database,
                invoice.id,
                {"state": str(InvoiceState.WRITTEN_OFF), "updated_at": store_instant(now)},
            )
        journal(
            database,
            clock,
            actor,
            action="invoice.write_off",
            entity="invoice",
            entity_id=invoice.id,
            detail={
                "number": invoice.number,
                "amount_cents": amount_cents,
                "reason": reason.strip(),
                "cleared": clears,
            },
        )
    return billing_store.get_invoice(database, invoice.id)


def write_offs_for(database: Database, number: str) -> list[WriteOff]:
    """Every write-off recorded against one invoice."""
    invoice = billing_store.find_invoice(database, number)
    if invoice is None:
        raise InputError("no invoice with that number", context={"number": number})
    return write_off_store.for_invoice(database, invoice.id)
