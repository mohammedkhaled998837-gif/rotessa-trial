"""Money coming back: payments against an invoice, and voiding one.

An invoice is a claim and a payment is the answer to it. Voiding is kept here
because a void corrects the claim rather than answering it.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.clock import Clock
from rotessa.domain import parties as party_store
from rotessa.domain.journal import journal
from rotessa.domain.timeline import refuse_future
from rotessa.errors import InputError, RuleError
from rotessa.ids import new_id
from rotessa.money import format_cents
from rotessa.specs.enums import InvoiceState, PaymentMethod
from rotessa.specs.transitions import INVOICE_MOVES, require_transition
from rotessa.store import billing as billing_store
from rotessa.store import credits as credit_store
from rotessa.store import instalments, ledger, refunds, write_offs
from rotessa.store import payments as payment_store
from rotessa.store.coerce import store_instant
from rotessa.store.database import Database
from rotessa.store.records import CreditNote, Invoice, Payment


def _status_after_payment(database: Database, invoice: Invoice) -> InvoiceState:
    outstanding = billing_store.outstanding(database, invoice.id)
    paid = billing_store.paid_total(database, invoice.id)
    # Money that is disputed is out of the due figure but not settled, so an
    # invoice with an open dispute is never paid however the rest adds up: the
    # funder still owes an answer about it.
    if outstanding == 0 and billing_store.open_disputed(database, invoice.id) == 0:
        return InvoiceState.PAID
    if paid > 0 or invoice.credited_cents > 0:
        return InvoiceState.PART_PAID
    return InvoiceState.ISSUED


def _issued_invoice(
    database: Database, number: str, *, action: str, received_on: date | None = None
) -> Invoice:
    """The invoice with this number, refusing one that cannot take a movement."""
    invoice = billing_store.find_invoice(database, number)
    if invoice is None:
        raise InputError("no invoice with that number", context={"number": number})
    if (
        invoice.state is InvoiceState.VOID
        and received_on is not None
        and invoice.issued_on is not None
        and invoice.voided_on is not None
        and invoice.issued_on <= received_on < invoice.voided_on
    ):
        return invoice
    if invoice.state in (InvoiceState.DRAFT, InvoiceState.VOID):
        raise RuleError(
            f"invoice {invoice.number} is {invoice.state}",
            hint=f"only an issued invoice can take a {action}",
            context={"number": invoice.number},
        )
    return invoice


def record_payment(
    database: Database,
    clock: Clock,
    *,
    number: str,
    amount_cents: int,
    actor: str,
    method: PaymentMethod = PaymentMethod.BANK_TRANSFER,
    received_on: date | None = None,
    reference: str | None = None,
) -> Invoice:
    """Book money against an issued invoice and move its state."""
    if amount_cents <= 0:
        raise InputError(
            "a payment must be greater than zero",
            context={"field": "amount", "value": str(amount_cents)},
        )
    day = received_on or clock.today()
    invoice = _issued_invoice(database, number, action="payment", received_on=day)
    twin = payment_store.duplicate_payment(
        database,
        invoice_id=invoice.id,
        amount_cents=amount_cents,
        received_on=day,
        reference=reference,
    )
    if twin is not None:
        raise RuleError(
            "that payment is already recorded",
            hint=(
                f"the same amount, day and reference was booked on "
                f"{twin.received_on.isoformat()}; check the bank line before booking it twice"
            ),
            context={
                "invoice": invoice.number,
                "payment": twin.id,
                "received_on": twin.received_on.isoformat(),
            },
        )
    outstanding = billing_store.outstanding(database, invoice.id)
    if invoice.issued_on is not None and invoice.issued_on <= day < clock.today():
        # A receipt entered late can predate a withdrawal or credit. Check the
        # claim then, while reserving cash already booked on later days.
        events = ledger.movements(database, invoice_id=invoice.id)
        if any(
            row["kind"] in ("void", "credit") and row["day_on"] > day.isoformat() for row in events
        ):
            available = sum(
                row["amount"]
                for row in events
                if row["day_on"] <= day.isoformat() or row["kind"] == "payment"
            )
            outstanding = max(
                outstanding,
                available
                - billing_store.open_disputed(database, invoice.id)
                - ledger.carried_reductions(database, invoice.id).get(invoice.id, 0),
            )
    if amount_cents > outstanding:
        raise RuleError(
            "the payment is larger than the amount owed",
            hint=f"{format_cents(outstanding)} is outstanding on {invoice.number}",
            context={"number": invoice.number, "outstanding_cents": outstanding},
        )
    refuse_future(
        day,
        today=clock.today(),
        field="received_on",
        message="money cannot be received on a day that has not happened",
    )
    with database.transaction():
        now = clock.now()
        payment_store.record_payment(
            database,
            Payment(
                id=new_id("pay", instant=now),
                invoice_id=invoice.id,
                amount_cents=amount_cents,
                received_on=day,
                method=method,
                reference=reference,
                actor=actor,
                created_at=now,
            ),
        )
        current = billing_store.get_invoice(database, invoice.id)
        billing_store.update_invoice(
            database,
            invoice.id,
            {
                "state": str(
                    current.state
                    if current.state is InvoiceState.VOID
                    else _status_after_payment(database, current)
                ),
                "updated_at": store_instant(now),
            },
        )
        journal(
            database,
            clock,
            actor,
            action="payment.record",
            entity="invoice",
            entity_id=invoice.id,
            detail={"number": invoice.number, "amount_cents": amount_cents},
        )
    return billing_store.get_invoice(database, invoice.id)


def credit_invoice(
    database: Database,
    clock: Clock,
    *,
    number: str,
    amount_cents: int,
    reason: str,
    actor: str,
    issued_on: date | None = None,
) -> Invoice:
    """Reduce what an invoice asks for, and say why.

    A credit is not a payment: it says part of the claim was never owed, so it
    reduces the invoice itself. That is why it is refused on a draft (nothing
    has been claimed yet) and on a paid invoice (the money was owed and paid;
    giving it back is a refund, not a correction).
    """
    if amount_cents <= 0:
        raise InputError(
            "a credit must be greater than zero",
            context={"field": "amount", "value": str(amount_cents)},
        )
    if not reason.strip():
        raise InputError("a credit needs a reason", hint="pass --reason")
    invoice = _issued_invoice(database, number, action="credit")
    outstanding = billing_store.outstanding(database, invoice.id)
    if outstanding == 0:
        raise RuleError(
            "there is nothing left to credit on that invoice",
            hint="a settled invoice is corrected by a refund, not a credit",
            context={"number": invoice.number},
        )
    if amount_cents > outstanding:
        raise RuleError(
            "the credit is larger than the amount owed",
            hint=f"{format_cents(outstanding)} is outstanding on {invoice.number}",
            context={"number": invoice.number, "outstanding_cents": outstanding},
        )
    day_on = issued_on or clock.today()
    refuse_future(
        day_on,
        today=clock.today(),
        field="issued_on",
        message="a credit cannot be dated in the future",
    )
    with database.transaction():
        now = clock.now()
        credit_store.insert(
            database,
            CreditNote(
                id=new_id("crn", instant=now),
                invoice_id=invoice.id,
                amount_cents=amount_cents,
                reason=reason.strip(),
                issued_on=day_on,
                created_at=now,
                created_by=actor,
            ),
        )
        billing_store.update_invoice(
            database,
            invoice.id,
            {
                "credited_cents": credit_store.total(database, invoice.id),
                "updated_at": store_instant(now),
            },
        )
        current = billing_store.get_invoice(database, invoice.id)
        billing_store.update_invoice(
            database,
            invoice.id,
            {"state": str(_status_after_payment(database, current))},
        )
        journal(
            database,
            clock,
            actor,
            action="invoice.credit",
            entity="invoice",
            entity_id=invoice.id,
            detail={
                "number": invoice.number,
                "amount_cents": amount_cents,
                "reason": reason.strip(),
            },
        )
    return billing_store.get_invoice(database, invoice.id)


def credits_for(database: Database, number: str) -> list[CreditNote]:
    """Every credit note raised against one invoice."""
    invoice = billing_store.find_invoice(database, number)
    if invoice is None:
        raise InputError("no invoice with that number", context={"number": number})
    return credit_store.for_invoice(database, invoice.id)


def withdrawal_hint(
    database: Database, invoice: Invoice, held: int, *, unpaid_run: bool = False
) -> str:
    """Give both commands the same route from a receipt to corrected care."""
    number = invoice.number
    if held < 0:
        return (
            f"Refunds exceed receipts by {format_cents(-held)}. "
            f"Reconcile invoice history {number} with the bank before withdrawing it."
        )
    if invoice.state is InvoiceState.WRITTEN_OFF and not held:
        return (
            f"Review invoice write-offs {number} with accounts. "
            "There is no command to reverse a final write-off."
        )
    steps = []
    if held:
        steps.append(
            f"refund the amount held (invoice refund {number} "
            f"--amount {format_cents(held, grouped=False)} --reason REASON)"
        )
    if billing_store.open_disputed(database, invoice.id):
        steps.append("review the open dispute and use invoice settle before withdrawal")
    if instalments.total(database, invoice.id):
        steps.append(f"cancel the old schedule (invoice plan-cancel {number} --reason REASON)")
    steps.append(f"withdraw the bill (invoice void {number} --reason REASON)")
    if unpaid_run:
        steps.append("withdraw the unpaid run (pay void)")
    steps.extend(
        [
            "correct the visit (visit correct)",
            "build again for the same period (invoice build) and issue it (invoice issue)",
        ]
    )
    if invoice.credited_cents or write_offs.total(database, invoice.id):
        steps.append("check the reductions carried to the new bill")
    if held or billing_store.paid_total(database, invoice.id):
        steps.append("record the receipt on the new bill (invoice pay) up to the amount due")
    return ", then ".join(steps)


def void_invoice(
    database: Database, clock: Clock, *, number: str, actor: str, reason: str
) -> Invoice:
    """Cancel an invoice that should never have been raised."""
    if not reason.strip():
        raise InputError("voiding an invoice needs a reason", hint="pass --reason")
    with database.transaction():
        invoice = billing_store.find_invoice(database, number)
        if invoice is None:
            raise InputError("no invoice with that number", context={"number": number})
        held = refunds.net_received(database, invoice.id)
        if held or invoice.state is InvoiceState.WRITTEN_OFF:
            if held > 0:
                message = f"invoice {number} still holds {format_cents(held)}"
            elif held < 0:
                message = f"invoice {number} has excess refunds"
            else:
                message = f"invoice {number} was written off and cannot be withdrawn"
            raise RuleError(
                message,
                hint=withdrawal_hint(database, invoice, held),
                context={"number": number, "paid_cents": held},
            )
        require_transition(invoice.state, InvoiceState.VOID, INVOICE_MOVES, entity="invoice")
        billing_store.update_invoice(
            database,
            invoice.id,
            {
                "state": str(InvoiceState.VOID),
                "voided_on": clock.today().isoformat(),
                "updated_at": store_instant(clock.now()),
            },
        )
        journal(
            database,
            clock,
            actor,
            action="invoice.void",
            entity="invoice",
            entity_id=invoice.id,
            detail={"number": invoice.number, "reason": reason.strip()},
        )
    return billing_store.get_invoice(database, invoice.id)


@dataclass(frozen=True, slots=True)
class Allocation:
    """One invoice's share of a lump sum that arrived for several of them."""

    number: str
    amount_cents: int
    due_on: date


def allocate_payment(
    database: Database,
    clock: Clock,
    *,
    funder_reference: str,
    amount_cents: int,
    actor: str,
    method: PaymentMethod = PaymentMethod.BANK_TRANSFER,
    received_on: date | None = None,
    reference: str | None = None,
) -> list[Allocation]:
    """Spread one payment across a funder's oldest unpaid invoices.

    A funder's finance team pays the month in one transfer, not one per invoice.
    The money has to land where the agency's own ageing report says it is owed,
    in the same order, so the two cannot disagree about which invoice was settled
    first: oldest due date first, and a disputed amount is not available to be
    paid because the funder is still holding it.
    """
    if amount_cents <= 0:
        raise InputError(
            "an allocation must be greater than zero",
            context={"field": "amount", "value": str(amount_cents)},
        )
    funder = party_store.require_funder(database, funder_reference)
    mine = billing_store.owed_invoices(database, funder_id=funder.id)
    available = sum(row.due_cents for row in mine)
    if not mine:
        raise RuleError(
            "nothing is owed to that funder",
            hint="there is no unpaid invoice to put the money against",
            context={"funder": funder.reference},
        )
    if amount_cents > available:
        raise RuleError(
            "the payment is larger than the amount owed",
            hint=(f"{format_cents(available)} is outstanding across {len(mine)} invoice(s)"),
            context={"funder": funder.reference, "outstanding_cents": available},
        )
    allocations: list[Allocation] = []
    left = amount_cents
    for row in mine:
        if left == 0:
            break
        share = min(left, row.due_cents)
        record_payment(
            database,
            clock,
            number=row.number,
            amount_cents=share,
            actor=actor,
            method=method,
            received_on=received_on,
            reference=reference,
        )
        allocations.append(Allocation(number=row.number, amount_cents=share, due_on=row.due_on))
        left -= share
    return allocations
