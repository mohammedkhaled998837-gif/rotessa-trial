"""Agreeing a payment schedule with a funder, and reading it back.

A schedule is the answer to "we cannot pay this month", and it is a promise the
tool should hold somebody to: the parts have to add up to exactly what is owed,
they have to be in date order, and there has to be more than one of them, because
a single instalment is just the invoice with a later date on it.

Payments still settle the invoice as one claim. Splitting a payment across parts
is arithmetic the funder's own statement does not do, and a tool that invents it
would disagree with them about the balance every month.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta

from rotessa.clock import Clock
from rotessa.domain.journal import journal
from rotessa.errors import InputError, RuleError
from rotessa.ids import new_id
from rotessa.money import allocate
from rotessa.specs.enums import InvoiceState
from rotessa.store import billing as billing_store
from rotessa.store import instalments as instalment_store
from rotessa.store.database import Database
from rotessa.store.records import Instalment

#: A schedule longer than this is a debt arrangement, not an instalment plan, and
#: it belongs with a person rather than in a command.
MAX_PARTS = 12


@dataclass(frozen=True, slots=True)
class DueInstalment:
    """One part of a schedule, as a report shows it."""

    invoice_number: str
    funder_reference: str
    sequence: int
    amount_cents: int
    due_on: date
    days_overdue: int


def plan(
    database: Database,
    clock: Clock,
    *,
    number: str,
    parts: int,
    first_due: date,
    every_days: int = 30,
    actor: str,
) -> list[Instalment]:
    """Split what is still owed into dated parts the funder has agreed to.

    The split is exact: ``allocate`` distributes the cents so the parts add up to
    the balance with no rounding left over, which is the only way a schedule and
    an invoice can both be right. A second schedule is refused while the first is
    still owed, because two schedules on one balance is how a funder ends up
    paying twice.
    """
    invoice = billing_store.find_invoice(database, number)
    if invoice is None:
        raise InputError("no invoice with that number", context={"number": number})
    if invoice.state not in (InvoiceState.ISSUED, InvoiceState.PART_PAID):
        raise RuleError(
            f"invoice {invoice.number} is {invoice.state}",
            hint="only an issued invoice can be paid by instalments",
            context={"number": invoice.number},
        )
    if parts < 2:
        raise InputError(
            "a schedule needs at least two instalments",
            hint="one instalment is the invoice with a later date on it",
            context={"field": "instalments", "value": str(parts)},
        )
    if parts > MAX_PARTS:
        raise InputError(
            f"a schedule of more than {MAX_PARTS} instalments needs a person",
            context={"field": "instalments", "value": str(parts)},
        )
    if every_days < 1:
        raise InputError(
            "the gap between instalments has to be at least a day",
            context={"field": "every", "value": str(every_days)},
        )
    outstanding = billing_store.outstanding(database, invoice.id)
    if outstanding == 0:
        raise RuleError(
            "there is nothing left to schedule on that invoice",
            context={"number": invoice.number},
        )
    if instalment_store.for_invoice(database, invoice.id):
        raise RuleError(
            "that invoice already has a schedule",
            hint="cancel the existing one before agreeing another",
            context={"number": invoice.number},
        )
    amounts = allocate(outstanding, [1] * parts)
    with database.transaction():
        now = clock.now()
        written: list[Instalment] = []
        for index, amount in enumerate(amounts, start=1):
            instalment = Instalment(
                id=new_id("ins", instant=now),
                invoice_id=invoice.id,
                sequence=index,
                amount_cents=amount,
                due_on=first_due + timedelta(days=every_days * (index - 1)),
                created_at=now,
                created_by=actor,
            )
            instalment_store.insert(database, instalment)
            written.append(instalment)
        journal(
            database,
            clock,
            actor,
            action="invoice.instalments",
            entity="invoice",
            entity_id=invoice.id,
            detail={
                "number": invoice.number,
                "parts": parts,
                "total_cents": outstanding,
                "first_due": first_due.isoformat(),
            },
        )
    return written


def schedule_for(database: Database, number: str) -> list[Instalment]:
    """The schedule recorded against one invoice, in date order."""
    invoice = billing_store.find_invoice(database, number)
    if invoice is None:
        raise InputError("no invoice with that number", context={"number": number})
    return instalment_store.for_invoice(database, invoice.id)


def due(database: Database, *, as_of: date) -> list[DueInstalment]:
    """Every instalment due by a date on an invoice that is still owed."""
    return [
        DueInstalment(
            invoice_number=number,
            funder_reference=funder,
            sequence=instalment.sequence,
            amount_cents=instalment.amount_cents,
            due_on=instalment.due_on,
            days_overdue=max(0, (as_of - instalment.due_on).days),
        )
        for instalment, number, funder in instalment_store.due_by(database, as_of=as_of)
    ]


def cancel(database: Database, clock: Clock, *, number: str, reason: str, actor: str) -> int:
    """Withdraw an agreed schedule, and say why.

    A funder who pays in full, or who stops answering, leaves a schedule that
    describes an agreement nobody is keeping. Leaving it in place would keep the
    parts on the due list, so it is removed and the reason is journalled: the
    dates a funder agreed to are a fact somebody will be asked about later.
    """
    if not reason.strip():
        raise InputError("cancelling a schedule needs a reason", hint="pass --reason")
    invoice = billing_store.find_invoice(database, number)
    if invoice is None:
        raise InputError("no invoice with that number", context={"number": number})
    if not instalment_store.for_invoice(database, invoice.id):
        raise RuleError(
            "that invoice has no schedule to cancel",
            context={"number": invoice.number},
        )
    with database.transaction():
        parts = instalment_store.clear(database, invoice.id)
        journal(
            database,
            clock,
            actor,
            action="invoice.instalments_cancelled",
            entity="invoice",
            entity_id=invoice.id,
            detail={"number": invoice.number, "parts": parts, "reason": reason.strip()},
        )
    return parts
