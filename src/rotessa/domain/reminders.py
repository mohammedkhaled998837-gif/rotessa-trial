"""Chasing an invoice that has not been paid.

A reminder is a record rather than a message: the tool does not send anything,
it keeps the day the invoice was chased and on what channel, so a second chase
on the same day is refused and the ageing report has something to count.
"""

from __future__ import annotations

from datetime import date

from rotessa.domain.base import Clock, DuplicateError, InputError, RuleError, journal, new_id
from rotessa.specs.enums import InvoiceState, ReminderChannel
from rotessa.store import billing as billing_store
from rotessa.store import reminders as reminder_store
from rotessa.store.coerce import store_day
from rotessa.store.database import Database
from rotessa.store.records import InvoiceReminder


def remind(
    database: Database,
    clock: Clock,
    *,
    number: str,
    actor: str,
    channel: ReminderChannel,
    sent_on: date | None = None,
    note: str = "",
) -> InvoiceReminder:
    """Record that the funder was chased about an unpaid invoice.

    A reminder is only meaningful on money that is actually owed: a draft has
    not been sent, a void invoice is not owed, and a paid one is settled. One
    reminder per invoice per day, because two coordinators chasing the same
    invoice on the same morning is one letter, not two.
    """
    invoice = billing_store.find_invoice(database, number)
    if invoice is None:
        raise InputError("no invoice with that number", context={"number": number})
    if invoice.state not in (InvoiceState.ISSUED, InvoiceState.PART_PAID):
        raise RuleError(
            f"invoice {invoice.number} is {invoice.state}, so there is nothing to chase",
            hint="only an issued or part-paid invoice can be chased",
            context={"invoice": invoice.number, "state": str(invoice.state)},
        )
    day = sent_on or clock.today()
    issued = invoice.issued_on
    if issued is None:
        raise RuleError(
            f"invoice {invoice.number} has no issue date to chase from",
            hint="issue the invoice first",
            context={"invoice": invoice.number},
        )
    if day < issued:
        raise InputError(
            "a reminder cannot be dated before the invoice was issued",
            context={"invoice": invoice.number, "issued_on": issued.isoformat()},
        )
    if reminder_store.last_sent_on(database, invoice.id) == store_day(day):
        raise DuplicateError(
            f"invoice {invoice.number} was already chased on {day.isoformat()}",
            hint="one reminder a day; wait until tomorrow",
            context={"invoice": invoice.number, "sent_on": day.isoformat()},
        )
    reminder = InvoiceReminder(
        id=new_id("rem", instant=clock.now()),
        invoice_id=invoice.id,
        sent_on=day,
        channel=channel,
        note=note.strip(),
        created_at=clock.now(),
        created_by=actor,
    )
    with database.transaction():
        reminder_store.insert(database, reminder)
        journal(
            database,
            clock,
            actor,
            action="invoice.remind",
            entity="invoice",
            entity_id=invoice.id,
            detail={"number": invoice.number, "channel": str(channel), "sent_on": day.isoformat()},
        )
    return reminder


def reminders_for(database: Database, number: str) -> list[InvoiceReminder]:
    """Every chase recorded against one invoice, oldest first."""
    invoice = billing_store.find_invoice(database, number)
    if invoice is None:
        raise InputError("no invoice with that number", context={"number": number})
    return reminder_store.for_invoice(database, invoice.id)
