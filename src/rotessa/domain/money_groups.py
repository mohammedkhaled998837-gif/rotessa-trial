"""The money reports grouped by the key a meeting actually asks about.

Each report beside this one answers a question in its own shape: write-offs as a
list, refunds as a list, chases as a list. The same rows added up by reason or by
funder answer the next question along - why did we give up on this money, who has
gone quiet - and they answer it without the reader adding the list up by hand.

Everything here reads the report's own rows, never the tables underneath, so a
grouped figure and the list it came from cannot disagree.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date

from rotessa.domain import cash as cash_rules
from rotessa.domain import collection_reports
from rotessa.domain import refunds as refund_rules
from rotessa.errors import InputError
from rotessa.store import billing as billing_store
from rotessa.store import parties as party_store
from rotessa.store import payments as payment_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class ReasonTotal:
    """One reason money was given up on or sent back, and what it came to."""

    reason: str
    lines: int
    amount_cents: int


@dataclass(frozen=True, slots=True)
class FunderTotal:
    """One funder's share of a report, and how many lines it came from."""

    funder_reference: str
    lines: int
    amount_cents: int


def chases_by_funder(
    database: Database,
    *,
    as_of: date,
    quiet_days: int,
    funder_reference: str | None = None,
) -> list[FunderTotal]:
    """Who has gone quiet, added up per funder.

    ``report chases`` lists the invoices to chase; a credit controller with twenty of
    them wants to know which funder to ring first, and that is this list: the funders
    ordered by what they owe, with the number of invoices behind each figure.
    """
    rows = collection_reports.chases_due(
        database, as_of=as_of, quiet_days=quiet_days, funder_reference=funder_reference
    )
    totals: dict[str, list[int]] = {}
    for row in rows:
        entry = totals.setdefault(row.funder_reference, [0, 0])
        entry[0] += 1
        entry[1] += row.due_cents
    return [
        FunderTotal(funder_reference=reference, lines=counts[0], amount_cents=counts[1])
        for reference, counts in sorted(totals.items(), key=lambda item: (-item[1][1], item[0]))
    ]


def expected_by_funder(
    database: Database, *, start: date, end: date, funder_reference: str | None = None
) -> list[FunderTotal]:
    """What should arrive in the window, added up per funder.

    The weekly view answers when the money comes; this answers from whom, which is
    the version a funder query is answered with.
    """
    totals: dict[str, list[int]] = {}
    for invoice in cash_rules.due_in_window(
        database, start=start, end=end, funder_reference=funder_reference
    ):
        entry = totals.setdefault(invoice.funder_reference, [0, 0])
        entry[0] += 1
        entry[1] += invoice.due_cents
    return [
        FunderTotal(funder_reference=reference, lines=counts[0], amount_cents=counts[1])
        for reference, counts in sorted(totals.items(), key=lambda item: (-item[1][1], item[0]))
    ]


def group_by_reason(
    pairs: Iterable[tuple[str, int]],
) -> list[ReasonTotal]:
    """Add up amounts by reason, biggest first, because that is the conversation."""
    totals: dict[str, list[int]] = {}
    for reason, amount in pairs:
        entry = totals.setdefault(reason, [0, 0])
        entry[0] += 1
        entry[1] += amount
    return [
        ReasonTotal(reason=reason, lines=counts[0], amount_cents=counts[1])
        for reason, counts in sorted(totals.items(), key=lambda item: (-item[1][1], item[0]))
    ]


def write_offs_by_reason(database: Database, *, start: date, end: date) -> list[ReasonTotal]:
    """Why the agency stopped asking, added up over a period.

    The reason is the record an auditor reads, so the same sentence written twice
    should be one line here: a report that listed "not pursued" and "Not pursued"
    separately would hide the size of the decision behind its spelling.
    """
    rows = collection_reports.write_offs(database, start=start, end=end)
    return group_by_reason((row.reason.strip().casefold(), row.amount_cents) for row in rows)


def refunds_by_reason(database: Database, *, start: date, end: date) -> list[ReasonTotal]:
    """Why money went back, added up over a period, on the same rule as the rest."""
    rows = refund_rules.refunds_in_period(database, start=start, end=end)
    return group_by_reason((row.reason.strip().casefold(), row.amount_cents) for row in rows)


@dataclass(frozen=True, slots=True)
class MonthTotal:
    """What one month of a report came to, and how many lines it was."""

    month_start: date
    lines: int
    amount_cents: int


def _month_start(day: date) -> date:
    return day.replace(day=1)


def group_by_month(pairs: Iterable[tuple[date, int]]) -> list[MonthTotal]:
    """Add amounts up by the month they happened in, oldest first."""
    totals: dict[date, list[int]] = {}
    for day_on, amount in pairs:
        entry = totals.setdefault(_month_start(day_on), [0, 0])
        entry[0] += 1
        entry[1] += amount
    return [
        MonthTotal(month_start=month, lines=counts[0], amount_cents=counts[1])
        for month, counts in sorted(totals.items())
    ]


@dataclass(frozen=True, slots=True)
class MonthDays:
    """How long the invoices of one month took to be paid."""

    month_start: date
    invoices: int
    average_days: int
    slowest_days: int


def dso_by_month(database: Database, *, start: date, end: date) -> list[MonthDays]:
    """Days to pay by the month the invoice was issued, which shows a slide early.

    The per-funder figure says who pays slowly. This says whether paying slowly is
    getting worse, which is the question a board asks when a funder's terms have not
    changed and the money is still arriving later. Only settled invoices count, and
    they are grouped by the month they were issued in, so a month that has barely
    been paid yet is not read as a month that paid badly.
    """
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    months: dict[date, list[int]] = {}
    for row in payment_store.settled_between(database, start=start, end=end):
        issued = date.fromisoformat(str(row["issued_on"]))
        paid = date.fromisoformat(str(row["paid_on"]))
        entry = months.setdefault(issued.replace(day=1), [0, 0, 0])
        days = max(0, (paid - issued).days)
        entry[0] += 1
        entry[1] += days
        entry[2] = max(entry[2], days)
    return [
        MonthDays(
            month_start=month,
            invoices=counts[0],
            average_days=counts[1] // counts[0],
            slowest_days=counts[2],
        )
        for month, counts in sorted(months.items())
    ]


@dataclass(frozen=True, slots=True)
class UnfundedLine:
    """One invoice line's unbilled minutes, with the client and funder it belongs to."""

    client_reference: str
    funder_reference: str
    invoice_number: str
    period_start: date
    minutes: int


@dataclass(frozen=True, slots=True)
class ClientMinutes:
    """What one client's care went beyond the cap, and over how many invoices."""

    client_reference: str
    invoices: int
    minutes: int


def unfunded_lines(database: Database, *, start: date, end: date) -> list[UnfundedLine]:
    """The unbilled minutes invoice line by invoice line, which both views add up.

    A void invoice is not care that happened, and an invoice outside the window is a
    different month's argument, so both are left out here rather than in each report:
    a per-funder figure and a per-client figure that disagreed about the same care
    would be two answers to one question.
    """
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    lines: list[UnfundedLine] = []
    for invoice in billing_store.list_invoices(database):
        if invoice.state.value == "void":
            continue
        if invoice.period_start < start or invoice.period_end > end:
            continue
        funder = party_store.get_funder(database, invoice.funder_id)
        for line in billing_store.lines_for(database, invoice.id):
            if line.funded or not line.minutes:
                continue
            lines.append(
                UnfundedLine(
                    client_reference=line.client_reference,
                    funder_reference=funder.reference,
                    invoice_number=invoice.number,
                    period_start=invoice.period_start,
                    minutes=line.minutes,
                )
            )
    return lines


def unfunded_by_client(database: Database, *, start: date, end: date) -> list[ClientMinutes]:
    """The care given beyond the cap, split by client, biggest first.

    A per-funder figure says whose cap is too low; a per-client one says which plan
    needs the conversation, and the invoice lines already carry the client. Invoices
    are counted once per client rather than once per line, so the count says how many
    bills the gap appeared on.
    """
    minutes: dict[str, int] = {}
    invoices: dict[str, set[str]] = {}
    for line in unfunded_lines(database, start=start, end=end):
        minutes[line.client_reference] = minutes.get(line.client_reference, 0) + line.minutes
        invoices.setdefault(line.client_reference, set()).add(line.invoice_number)
    return [
        ClientMinutes(client_reference=client, invoices=len(invoices[client]), minutes=count)
        for client, count in sorted(minutes.items(), key=lambda item: (-item[1], item[0]))
    ]
