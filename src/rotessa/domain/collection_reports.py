"""What is owed and who is quiet: the reports that decide who to chase.

They read invoices, payments and reminders and answer the questions a credit
controller asks in order: what is late, who has gone quiet, how long each funder
usually takes, and what the agency has given up on. They live apart from the
operational money reports because they grew past the size this repository allows
a file to reach, and because they are one conversation.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.domain.reports import _validate
from rotessa.errors import InputError
from rotessa.money import daily_interest, round_half_away
from rotessa.store import billing as billing_store
from rotessa.store import payments as payment_store
from rotessa.store import reminders as reminder_store
from rotessa.store import write_offs as write_off_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class DaysToPay:
    """How long one funder took to settle the invoices it was sent."""

    funder_reference: str
    invoices: int
    average_days: int
    slowest_days: int


def days_to_pay(
    database: Database, *, start: date, end: date, funder_reference: str | None = None
) -> list[DaysToPay]:
    """The average days between an invoice being issued and the last payment.

    The window is chosen by when the invoice was issued, not when it was paid, so
    a funder that has just started paying late is visible now rather than next
    quarter. Only settled invoices are counted: an unpaid one has no answer yet,
    and averaging the age of an unpaid invoice into it would measure something
    else and call it the same thing.
    """
    _validate(start, end)
    rows = payment_store.settled_between(database, start=start, end=end)
    wanted = funder_reference.strip().upper() if funder_reference else None
    totals: dict[str, list[int]] = {}
    for row in rows:
        issued_on = date.fromisoformat(str(row["issued_on"]))
        paid_on = date.fromisoformat(str(row["paid_on"]))
        funder = str(row["funder"])
        if wanted is not None and funder != wanted:
            continue
        days = max(0, (paid_on - issued_on).days)
        totals.setdefault(funder, []).append(days)
    return [
        DaysToPay(
            funder_reference=funder,
            invoices=len(days),
            average_days=round_half_away(sum(days), len(days)),
            slowest_days=max(days),
        )
        for funder, days in sorted(totals.items())
    ]


@dataclass(frozen=True, slots=True)
class ChaseDue:
    """An invoice that is late and has gone quiet for too long."""

    invoice_number: str
    funder_reference: str
    due_on: date
    due_cents: int
    last_chased_on: date | None
    days_since_chase: int | None


def chases_due(
    database: Database,
    *,
    as_of: date,
    quiet_days: int = 14,
    funder_reference: str | None = None,
) -> list[ChaseDue]:
    """Invoices that are late and have not been chased inside the quiet window.

    The ageing report says what is owed and the reminders say what was sent;
    neither says who has gone quiet. An invoice never chased has no last date at
    all, and that is the case worth showing first, so it is reported with no
    number rather than a made-up one.
    """
    if quiet_days < 1:
        raise InputError(
            "the quiet window has to be at least one day",
            context={"field": "quiet-days", "value": str(quiet_days)},
        )
    rows: list[ChaseDue] = []
    wanted = funder_reference.strip().upper() if funder_reference else None
    for outstanding in billing_store.ageing(database, as_of=as_of):
        if wanted is not None and outstanding.funder_reference != wanted:
            continue
        invoice = billing_store.find_invoice(database, outstanding.number)
        if invoice is None:  # pragma: no cover - the ageing row came from this table
            continue
        sent = reminder_store.last_sent_on(database, invoice.id)
        last_chased = date.fromisoformat(sent) if sent else None
        since = (as_of - last_chased).days if last_chased else None
        if since is not None and since < quiet_days:
            continue
        rows.append(
            ChaseDue(
                invoice_number=outstanding.number,
                funder_reference=outstanding.funder_reference,
                due_on=outstanding.due_on,
                due_cents=outstanding.due_cents,
                last_chased_on=last_chased,
                days_since_chase=since,
            )
        )
    rows.sort(key=lambda row: (row.last_chased_on or date.min, row.due_on, row.invoice_number))
    return rows


@dataclass(frozen=True, slots=True)
class WriteOffLine:
    """One balance given up on, as a period report shows it."""

    invoice_number: str
    funder_reference: str
    written_off_on: date
    amount_cents: int
    reason: str
    created_by: str


def write_offs(database: Database, *, start: date, end: date) -> list[WriteOffLine]:
    """The balances given up on in a period, oldest first.

    A write-off is money the agency decided not to collect, so the report says
    which funder, how much and why: a total with no reasons beside it is a figure
    nobody can defend in an audit.
    """
    _validate(start, end)
    rows = write_off_store.between_with_invoice(database, start=start, end=end)
    return [
        WriteOffLine(
            invoice_number=str(row["number"]),
            funder_reference=str(row["funder"]),
            written_off_on=date.fromisoformat(str(row["written_off_on"])),
            amount_cents=int(str(row["amount_cents"])),
            reason=str(row["reason"]),
            created_by=str(row["created_by"]),
        )
        for row in rows
    ]


@dataclass(frozen=True, slots=True)
class InterestDue:
    """Interest accrued on one late invoice at a stated annual rate."""

    invoice_number: str
    funder_reference: str
    due_on: date
    due_cents: int
    days_late: int
    interest_cents: int


def late_interest(
    database: Database,
    *,
    as_of: date,
    rate_bp: int,
    funder_reference: str | None = None,
) -> list[InterestDue]:
    """Interest on every invoice that is late as of a date, at an annual rate.

    It is calculated and reported, never added to an invoice: interest is a claim
    the agency decides to make, and a tool that silently inflates what a funder
    owes is a tool nobody can reconcile. The days counted are the days the money
    is late, so an invoice due today has none.
    """
    if rate_bp < 0:
        raise InputError(
            "the interest rate cannot be negative",
            context={"field": "rate", "value": str(rate_bp)},
        )
    wanted = funder_reference.strip().upper() if funder_reference else None
    rows: list[InterestDue] = []
    for outstanding in billing_store.ageing(database, as_of=as_of):
        if wanted is not None and outstanding.funder_reference != wanted:
            continue
        days_late = (as_of - outstanding.due_on).days
        if days_late <= 0:
            # An invoice due today is not late, and a row with no interest is
            # noise in a report about interest.
            continue
        rows.append(
            InterestDue(
                invoice_number=outstanding.number,
                funder_reference=outstanding.funder_reference,
                due_on=outstanding.due_on,
                due_cents=outstanding.due_cents,
                days_late=days_late,
                interest_cents=daily_interest(
                    outstanding.due_cents, days=days_late, rate_bp=rate_bp
                ),
            )
        )
    rows.sort(key=lambda row: (row.funder_reference, row.due_on, row.invoice_number))
    return rows
