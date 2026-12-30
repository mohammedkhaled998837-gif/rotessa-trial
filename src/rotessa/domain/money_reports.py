"""The money reports: what is late, what was delivered unfunded, what is queried.

These read the same invoices and visits as everything else and answer a funder's
questions rather than an operational one, so they live beside the operational
reports rather than inside them.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.domain import money_groups
from rotessa.domain.reports import _validate
from rotessa.store import billing as billing_store
from rotessa.store import disputes as dispute_store
from rotessa.store import parties as party_store
from rotessa.store.database import Database

AGEING_BUCKETS: tuple[tuple[str, int, int], ...] = (
    ("1-30 days", 0, 30),
    ("31-60 days", 31, 60),
    ("61-90 days", 61, 90),
    ("over 90 days", 91, 10_000),
)


@dataclass(frozen=True, slots=True)
class AgeingBucket:
    label: str
    invoice_count: int
    due_cents: int


def unfunded_minutes(database: Database, *, start: date, end: date) -> int:
    """Delivered minutes beyond the funder cap, from the invoices raised."""
    _validate(start, end)
    rows = billing_store.list_invoices(database)
    total = 0
    for invoice in rows:
        if invoice.state.value == "void":
            continue
        if invoice.period_start < start or invoice.period_end > end:
            continue
        for line in billing_store.lines_for(database, invoice.id):
            if not line.funded:
                total += line.minutes
    return total


@dataclass(frozen=True, slots=True)
class UnfundedByFunder:
    """Minutes delivered beyond one funder's cap, and what they would have cost."""

    funder_reference: str
    minutes: int
    invoices: int


def unfunded_by_funder(database: Database, *, start: date, end: date) -> list[UnfundedByFunder]:
    """The same unfunded minutes, split by funder.

    A total says the agency gave away care; a per-funder figure says whose cap is
    too low, which is the conversation that changes it.
    """
    _validate(start, end)
    minutes: dict[str, int] = {}
    invoices: dict[str, set[str]] = {}
    for line in money_groups.unfunded_lines(database, start=start, end=end):
        minutes[line.funder_reference] = minutes.get(line.funder_reference, 0) + line.minutes
        invoices.setdefault(line.funder_reference, set()).add(line.invoice_number)
    return [
        UnfundedByFunder(
            funder_reference=reference, minutes=count, invoices=len(invoices[reference])
        )
        for reference, count in sorted(minutes.items())
    ]


def ageing(
    database: Database, *, as_of: date, funder_reference: str | None = None
) -> list[AgeingBucket]:
    """Outstanding invoices bucketed by days past their due date.

    The funder filter is here rather than in the command because the provision
    report reads this function too, and a filter applied in one caller is how two
    reports start disagreeing about the same debt.
    """
    buckets = [
        AgeingBucket(label=label, invoice_count=0, due_cents=0) for label, _, _ in AGEING_BUCKETS
    ]
    wanted = funder_reference.strip().upper() if funder_reference else None
    counted: set[tuple[int, str]] = set()
    for invoice in billing_store.ageing(database, as_of=as_of):
        if wanted is not None and invoice.funder_reference != wanted:
            continue
        days_late = (as_of - invoice.due_on).days
        for index, (_, low, high) in enumerate(AGEING_BUCKETS):
            if low <= days_late <= high:
                current = buckets[index]
                buckets[index] = AgeingBucket(
                    label=current.label,
                    invoice_count=current.invoice_count
                    + int((index, invoice.number) not in counted),
                    due_cents=current.due_cents + invoice.due_cents,
                )
                counted.add((index, invoice.number))
                break
    return buckets


@dataclass(frozen=True, slots=True)
class OpenDispute:
    """One argument a funder has not answered, and how long it has been open."""

    invoice_number: str
    funder_reference: str
    amount_cents: int
    opened_on: date
    days_open: int
    reason: str


def open_disputes(
    database: Database, *, as_of: date, funder_reference: str | None = None
) -> list[OpenDispute]:
    """Every dispute still waiting on the funder, oldest argument first.

    A disputed invoice leaves the ageing report, which is right for the money and
    wrong for the work: nobody chasing it means it sits there until somebody
    remembers. This is the list that says who is waiting on whom, and for how long.
    """
    rows: list[OpenDispute] = []
    wanted = funder_reference.strip().upper() if funder_reference else None
    for dispute in dispute_store.open_disputes(database, as_of=as_of):
        invoice = billing_store.get_invoice(database, dispute.invoice_id)
        funder = party_store.get_funder(database, invoice.funder_id)
        if wanted is not None and funder.reference != wanted:
            continue
        rows.append(
            OpenDispute(
                invoice_number=invoice.number,
                funder_reference=funder.reference,
                amount_cents=dispute.amount_cents,
                opened_on=dispute.opened_on,
                days_open=(as_of - dispute.opened_on).days,
                reason=dispute.reason,
            )
        )
    rows.sort(key=lambda row: (row.opened_on, row.invoice_number))
    return rows


#: How long an argument has been open, in the bands a credit controller reads.
DISPUTE_BUCKETS: tuple[tuple[str, int, int], ...] = (
    ("0-14 days", 0, 14),
    ("15-30 days", 15, 30),
    ("31-60 days", 31, 60),
    ("61+ days", 61, 10_000),
)


@dataclass(frozen=True, slots=True)
class DisputeBand:
    """The arguments a funder has left open in one age band, and what they hold."""

    label: str
    disputes: int
    held_cents: int


def dispute_ageing(
    database: Database, *, as_of: date, funder_reference: str | None = None
) -> list[DisputeBand]:
    """Open disputes by how long they have been open, oldest band last.

    ``report disputes`` lists the arguments one by one, which is what somebody
    working them needs. This is the same rows counted: an argument open for two
    months is money the agency cannot bill and cannot chase, and a count says how
    much of the ledger is stuck that way.
    """
    bands = [DisputeBand(label=label, disputes=0, held_cents=0) for label, _, _ in DISPUTE_BUCKETS]
    for dispute in open_disputes(database, as_of=as_of, funder_reference=funder_reference):
        for index, (_, low, high) in enumerate(DISPUTE_BUCKETS):
            if low <= dispute.days_open <= high:
                current = bands[index]
                bands[index] = DisputeBand(
                    label=current.label,
                    disputes=current.disputes + 1,
                    held_cents=current.held_cents + dispute.amount_cents,
                )
                break
    return bands


@dataclass(frozen=True, slots=True)
class FunderDebt:
    """What one funder owes, and how much of it is late."""

    funder_reference: str
    invoices: int
    due_cents: int
    overdue_cents: int
    oldest_days: int


def ageing_by_funder(
    database: Database, *, as_of: date, funder_reference: str | None = None
) -> list[FunderDebt]:
    """The same debt the ageing bands count, added up per funder instead.

    The bands answer "how late is the money"; a finance meeting asks "who owes it",
    and answering that from the bands means adding rows up by hand. A funder with
    nothing late is absent rather than a row of zeroes, and the funders are ordered
    by what they owe so the biggest conversation is the first line.
    """
    wanted = funder_reference.strip().upper() if funder_reference else None
    totals: dict[str, list[int]] = {}
    seen: set[str] = set()
    for invoice in billing_store.ageing(database, as_of=as_of):
        if wanted is not None and invoice.funder_reference != wanted:
            continue
        days_late = max(0, (as_of - invoice.due_on).days)
        entry = totals.setdefault(invoice.funder_reference, [0, 0, 0, 0])
        entry[0] += int(invoice.number not in seen)
        seen.add(invoice.number)
        entry[1] += invoice.due_cents
        if days_late > 0:
            entry[2] += invoice.due_cents
        entry[3] = max(entry[3], days_late)
    return [
        FunderDebt(
            funder_reference=reference,
            invoices=counts[0],
            due_cents=counts[1],
            overdue_cents=counts[2],
            oldest_days=counts[3],
        )
        for reference, counts in sorted(totals.items(), key=lambda item: (-item[1][1], item[0]))
    ]
