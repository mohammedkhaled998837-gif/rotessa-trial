"""Drafting a funder invoice, and issuing it.

The draft is the invoice before it means anything: it carries the visits, the
funded and unfunded minutes and the lines priced from them. Issuing it takes the
next number in the sequence and is what makes it something a funder owes.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta

from rotessa.domain import arrears
from rotessa.domain.base import Clock, InputError, RuleError, journal, new_id
from rotessa.domain.funding import ClientBilling, draft_for_funder

# The invoice page and the tax report both read this share; it is re-exported here because
# callers have always found it beside the builder.
from rotessa.domain.tax_share import tax_after_credits  # noqa: F401
from rotessa.domain.timeline import refuse_future
from rotessa.specs.enums import InvoiceState
from rotessa.specs.transitions import INVOICE_MOVES, require_transition
from rotessa.store import billing as billing_store
from rotessa.store import billing_reports, invoice_visits, pricing
from rotessa.store import notices as notice_store
from rotessa.store import parties as party_store
from rotessa.store.coerce import store_instant
from rotessa.store.database import Database
from rotessa.store.records import Invoice, InvoiceLine
from rotessa.store.settings import SEQUENCE_INVOICE, format_invoice_number, take_number


def build_invoice(
    database: Database,
    clock: Clock,
    *,
    funder_reference: str,
    period_start: date,
    period_end: date,
    actor: str,
    tax_bp: int | None = None,
    tax_reason: str | None = None,
    description: str | None = None,
) -> Invoice:
    """Create the draft invoice for a funder's period."""
    with database.transaction():
        funder = party_store.find_funder(database, funder_reference)
        if funder is None:
            raise InputError(
                "no funder with that reference", context={"reference": funder_reference}
            )
        arrears.refuse_when_at_limit(database, funder, as_of=clock.today())
        existing = billing_reports.overlapping_period_invoice(
            database, funder_id=funder.id, period_start=period_start, period_end=period_end
        )
        if existing is not None:
            raise RuleError(
                "that period overlaps an invoice that already exists",
                hint=(
                    f"invoice {existing.number} covers "
                    f"{existing.period_start.isoformat()}..{existing.period_end.isoformat()}; "
                    "void it first, or bill a period that does not share a day with it"
                ),
                context={
                    "funder": funder.reference,
                    "invoice": existing.number,
                    "invoice_period": (
                        f"{existing.period_start.isoformat()}..{existing.period_end.isoformat()}"
                    ),
                },
            )
        draft = draft_for_funder(
            database,
            funder_reference=funder.reference,
            period_start=period_start,
            period_end=period_end,
            tax_bp=tax_bp,
            tax_reason=tax_reason,
            description=description,
        )
        if not draft.lines:
            raise RuleError(
                "there is nothing to invoice for that period",
                hint="no completed visits were delivered to this funder",
                context={"funder": funder.reference},
            )
        retained = draft.retained_cents
        now = clock.now()
        number = take_number(database, SEQUENCE_INVOICE)
        invoice = Invoice(
            id=new_id("inv", instant=now),
            number=format_invoice_number(number, year=now.year),
            funder_id=funder.id,
            period_start=period_start,
            period_end=period_end,
            state=InvoiceState.DRAFT,
            issued_on=None,
            due_on=None,
            minutes_billed=draft.minutes_billed,
            subtotal_cents=draft.subtotal_cents,
            tax_cents=draft.tax_cents,
            total_cents=draft.total_cents - retained,
            credited_cents=0,
            retained_cents=retained,
            created_at=now,
            updated_at=now,
        )
        billing_store.insert_invoice(database, invoice)
        pricing.save(database, invoice.id, draft.terms)
        position = 0
        for billing, amount in draft.lines:
            for item in billing.allocations:
                invoice_visits.save(
                    database,
                    invoice.id,
                    item.visit.id,
                    item.funded_minutes,
                    item.unfunded_minutes,
                    billing.rate_cents,
                )
            # A line with no minutes in it is not a line: the table refuses one,
            # and a client whose care was all unfunded has nothing to charge.
            if billing.funded_minutes > 0:
                visit_label = "visit" if billing.visits == 1 else "visits"
                _add_line(
                    database,
                    invoice_id=invoice.id,
                    position=position,
                    billing=billing,
                    rate_cents=billing.rate_cents,
                    amount_cents=amount,
                    funded=True,
                    description=(
                        (draft.terms.description + " - " if draft.terms.description else "")
                        + f"{billing.visits} {visit_label}, {billing.funded_minutes} funded minutes"
                    ),
                    now=now,
                )
                position += 1
            if billing.unfunded_minutes > 0:
                _add_line(
                    database,
                    invoice_id=invoice.id,
                    position=position,
                    billing=billing,
                    rate_cents=billing.rate_cents,
                    amount_cents=0,
                    funded=False,
                    description=(
                        f"{billing.unfunded_minutes} minutes beyond the funded cap, "
                        "delivered and not charged"
                    ),
                    now=now,
                )
                position += 1
        journal(
            database,
            clock,
            actor,
            action="invoice.build",
            entity="invoice",
            entity_id=invoice.id,
            detail={
                "number": invoice.number,
                "funder": funder.reference,
                "period": f"{period_start.isoformat()}..{period_end.isoformat()}",
                "total_cents": invoice.total_cents,
                "pricing": draft.terms.payload(),
                "pricing_notice": draft.terms.notice,
            },
        )
        return invoice


def _add_line(
    database: Database,
    *,
    invoice_id: str,
    position: int,
    billing: ClientBilling,
    rate_cents: int,
    amount_cents: int,
    funded: bool,
    description: str,
    now: datetime,
) -> None:
    """Write one invoice line for a client's period.

    The funded and unfunded lines carry the same fields and differ only in what
    they say and whether they charge, so they share one builder: a line that
    forgot its client reference or its visit count would be an invoice nobody
    could reconcile.
    """
    billing_store.add_line(
        database,
        InvoiceLine(
            id=new_id("ivl", instant=now),
            invoice_id=invoice_id,
            position=position,
            client_reference=billing.client_reference,
            description=description,
            visits=billing.visits if funded else billing.unfunded_visits,
            minutes=billing.funded_minutes if funded else billing.unfunded_minutes,
            rate_cents=rate_cents,
            amount_cents=amount_cents,
            funded=funded,
        ),
    )


def issue_invoice(
    database: Database, clock: Clock, *, number: str, actor: str, issued_on: date | None = None
) -> Invoice:
    """Give a draft its dates and its status."""
    invoice = billing_store.find_invoice(database, number)
    if invoice is None:
        raise InputError("no invoice with that number", context={"number": number})
    require_transition(invoice.state, InvoiceState.ISSUED, INVOICE_MOVES, entity="invoice")
    funder = party_store.get_funder(database, invoice.funder_id)
    ended = notice_store.ends_by_funder(database).get(funder.id)
    if ended is not None and invoice.period_start > ended:
        raise RuleError(
            "that contract ended before this invoice period started",
            hint="void the invoice, or bill the days the contract covered",
            context={
                "number": invoice.number,
                "period_start": invoice.period_start.isoformat(),
                "contract_ended": ended.isoformat(),
            },
        )
    day = issued_on or clock.today()
    refuse_future(
        day,
        today=clock.today(),
        field="issued_on",
        message="an invoice cannot be dated in the future",
    )
    due = day + timedelta(days=funder.payment_terms_days)
    with database.transaction():
        billing_store.update_invoice(
            database,
            invoice.id,
            {
                "state": str(InvoiceState.ISSUED),
                "issued_on": day.isoformat(),
                "due_on": due.isoformat(),
                "updated_at": store_instant(clock.now()),
            },
        )
        journal(
            database,
            clock,
            actor,
            action="invoice.issue",
            entity="invoice",
            entity_id=invoice.id,
            detail={
                "number": invoice.number,
                "issued_on": day.isoformat(),
                "due_on": due.isoformat(),
            },
        )
    return billing_store.get_invoice(database, invoice.id)
