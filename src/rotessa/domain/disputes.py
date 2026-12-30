"""Money a funder is holding back while they query it.

A dispute is neither a payment nor a credit. While it is open the invoice is
still claimed in full and not yet owed in part, so the disputed money leaves the
due figure and stays on the invoice. Settling it is the only thing that moves it
for good: accepted means the funder was right and the money becomes a credit
note, rejected means the claim stands and it goes back to being owed.
"""

from __future__ import annotations

from datetime import date

from rotessa.clock import Clock
from rotessa.domain.journal import journal
from rotessa.domain.payments import credit_invoice
from rotessa.domain.timeline import refuse_future
from rotessa.errors import InputError, RuleError
from rotessa.ids import new_id
from rotessa.money import format_cents
from rotessa.specs.enums import InvoiceState
from rotessa.store import billing as billing_store
from rotessa.store import disputes as dispute_store
from rotessa.store.database import Database
from rotessa.store.records import Invoice, InvoiceDispute

#: The two ways a dispute ends. Accepting concedes the money and credits it;
#: rejecting it puts the claim back on the invoice unchanged.
OUTCOMES = ("accepted", "rejected")

#: The invoice states that can take a dispute. A draft has not been asked for and
#: a void has been withdrawn, so there is nothing for a funder to argue about.
DISPUTABLE_STATES = (InvoiceState.ISSUED, InvoiceState.PART_PAID)


def _disputable_invoice(database: Database, number: str) -> Invoice:
    invoice = billing_store.find_invoice(database, number)
    if invoice is None:
        raise InputError("no invoice with that number", context={"number": number})
    if invoice.state not in DISPUTABLE_STATES:
        raise RuleError(
            f"invoice {invoice.number} is {invoice.state}",
            hint="only an issued invoice can be disputed",
            context={"number": invoice.number},
        )
    return invoice


def open_dispute(
    database: Database,
    clock: Clock,
    *,
    number: str,
    amount_cents: int,
    reason: str,
    actor: str,
    opened_on: date | None = None,
) -> InvoiceDispute:
    """Hold part of an invoice while the funder queries it."""
    if amount_cents <= 0:
        raise InputError(
            "a dispute must be greater than zero",
            context={"field": "amount", "value": str(amount_cents)},
        )
    if not reason.strip():
        raise InputError("a dispute needs a reason", hint="pass --reason")
    invoice = _disputable_invoice(database, number)
    outstanding = billing_store.outstanding(database, invoice.id)
    if amount_cents > outstanding:
        raise RuleError(
            "the dispute is larger than the amount owed",
            hint=f"{format_cents(outstanding)} is outstanding on {invoice.number}",
            context={"number": invoice.number, "outstanding_cents": outstanding},
        )
    day_on = opened_on or clock.today()
    refuse_future(
        day_on,
        today=clock.today(),
        field="opened_on",
        message="a dispute cannot be opened in the future",
    )
    with database.transaction():
        now = clock.now()
        dispute = InvoiceDispute(
            id=new_id("dsp", instant=now),
            invoice_id=invoice.id,
            amount_cents=amount_cents,
            reason=reason.strip(),
            opened_on=day_on,
            resolved_on=None,
            outcome=None,
            note=None,
            created_at=now,
            created_by=actor,
        )
        dispute_store.insert(database, dispute)
        journal(
            database,
            clock,
            actor,
            action="invoice.dispute",
            entity="invoice",
            entity_id=invoice.id,
            detail={
                "number": invoice.number,
                "dispute": dispute.id,
                "amount_cents": amount_cents,
                "reason": dispute.reason,
            },
        )
    return dispute


def settle_dispute(
    database: Database,
    clock: Clock,
    *,
    dispute_id: str,
    outcome: str,
    actor: str,
    note: str | None = None,
    resolved_on: date | None = None,
) -> tuple[Invoice, InvoiceDispute]:
    """Close a dispute, either conceding the money or holding the claim.

    Accepting it is a credit note, not a payment: the agency agrees the money was
    never owed. That is why it goes through the same credit path, so an invoice
    cannot end up credited twice for the same argument.
    """
    if outcome not in OUTCOMES:
        raise InputError(
            "a dispute ends as accepted or rejected",
            hint="pass --outcome accepted or --outcome rejected",
            context={"field": "outcome", "value": outcome},
        )
    dispute = dispute_store.get(database, dispute_id)
    if dispute.resolved_on is not None:
        raise RuleError(
            "that dispute is already settled",
            hint=f"it was {dispute.outcome} on {dispute.resolved_on.isoformat()}",
            context={"dispute": dispute.id, "outcome": dispute.outcome or ""},
        )
    invoice = billing_store.get_invoice(database, dispute.invoice_id)
    day_on = resolved_on or clock.today()
    refuse_future(
        day_on,
        today=clock.today(),
        field="resolved_on",
        message="a dispute cannot be settled in the future",
    )
    with database.transaction():
        dispute_store.settle(
            database,
            dispute_id=dispute.id,
            outcome=outcome,
            resolved_on=day_on,
            note=note.strip() if note and note.strip() else None,
        )
        if outcome == "accepted":
            invoice = credit_invoice(
                database,
                clock,
                number=invoice.number,
                amount_cents=dispute.amount_cents,
                reason=f"dispute {dispute.id}: {dispute.reason}",
                actor=actor,
                issued_on=day_on,
            )
        journal(
            database,
            clock,
            actor,
            action="invoice.dispute_settled",
            entity="invoice",
            entity_id=invoice.id,
            detail={
                "number": invoice.number,
                "dispute": dispute.id,
                "outcome": outcome,
                "amount_cents": dispute.amount_cents,
            },
        )
        invoice = billing_store.get_invoice(database, invoice.id)
    return invoice, dispute_store.get(database, dispute.id)


def disputes_for(database: Database, number: str) -> list[InvoiceDispute]:
    """Every dispute raised on one invoice, settled or not."""
    invoice = billing_store.find_invoice(database, number)
    if invoice is None:
        raise InputError("no invoice with that number", context={"number": number})
    return dispute_store.for_invoice(database, invoice.id)
