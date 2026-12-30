"""Money in and money out, week by week.

The reports beside this one answer what is owed; this answers what moved. An agency
that invoiced well and collected nothing sees it here on the week it happened rather
than in an ageing report a month later, which is the difference between noticing and
explaining.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta

from rotessa.errors import InputError
from rotessa.store import billing as billing_store
from rotessa.store import billing_reports
from rotessa.store import payments as payment_store
from rotessa.store import refunds as refund_store
from rotessa.store.billing import OutstandingInvoice
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class CashWeek:
    """One week of money: what was asked for, what arrived, what went back."""

    week_start: date
    invoiced_cents: int
    received_cents: int
    refunded_cents: int

    @property
    def net_cents(self) -> int:
        return self.received_cents - self.refunded_cents


@dataclass(frozen=True, slots=True)
class ExpectedWeek:
    """One week of money expected: how many invoices are due and what they add up to."""

    week_start: date
    invoices: int
    expected_cents: int


def _week_start(day: date) -> date:
    """The Monday of the week a day falls in, which is how the weeks are grouped."""
    return day - timedelta(days=day.weekday())


def cash_flow(database: Database, *, start: date, end: date) -> list[CashWeek]:
    """Every week in the window, with the three movements a cash view adds up.

    Weeks with nothing in them are kept: a gap in a cash report is a fact, and a
    week that disappears from the table is a week somebody has to explain.
    """
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    weeks: dict[date, list[int]] = {}
    first = _week_start(start)
    while first <= end:
        weeks[first] = [0, 0, 0]
        first += timedelta(days=7)
    for week, amount in billing_reports.invoiced_by_week(database, start=start, end=end):
        bucket = weeks.get(week)
        if bucket is not None:
            bucket[0] += amount
    for row in payment_store.received_between(database, start=start, end=end):
        bucket = weeks.get(_week_start(date.fromisoformat(str(row["day_on"]))))
        if bucket is not None:
            bucket[1] += int(str(row["amount"]))
    for row in refund_store.sent_between(database, start=start, end=end):
        bucket = weeks.get(_week_start(date.fromisoformat(str(row["day_on"]))))
        if bucket is not None:
            bucket[2] += int(str(row["amount"]))
    return [
        CashWeek(
            week_start=week,
            invoiced_cents=amounts[0],
            received_cents=amounts[1],
            refunded_cents=amounts[2],
        )
        for week, amounts in sorted(weeks.items())
    ]


def due_in_window(
    database: Database, *, start: date, end: date, funder_reference: str | None = None
) -> list[OutstandingInvoice]:
    """The invoices due in a window that still owe money at its close.

    Both views of the forecast read this: the weekly one adds the rows into weeks,
    the per-funder one adds them into funders. One filter, so the two cannot
    disagree about which invoices are expected.
    """
    wanted = funder_reference.strip().upper() if funder_reference else None
    return [
        invoice
        for invoice in billing_store.ageing(database, as_of=end)
        if (wanted is None or invoice.funder_reference == wanted) and start <= invoice.due_on <= end
    ]


def expected_in_window(
    database: Database,
    *,
    start: date,
    end: date,
    funder_reference: str | None = None,
) -> list[ExpectedWeek]:
    """What is due to arrive in the window, week by week, from the invoices still open.

    The amount is what each invoice still owes rather than what it asked for, so a
    part-paid invoice forecasts the rest and a settled one is not in the list at all.
    An invoice already past its due date is not here either: it was expected before
    the window opened, and the ageing report is where it belongs.

    Weeks with nothing due are kept, for the same reason the cash view keeps its
    empty weeks: a week that disappears from a forecast is a week somebody plans
    around and then has to explain.
    """
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    weeks: dict[date, list[int]] = {}
    first = _week_start(start)
    while first <= end:
        weeks[first] = [0, 0]
        first += timedelta(days=7)
    for invoice in due_in_window(database, start=start, end=end, funder_reference=funder_reference):
        bucket = weeks.get(_week_start(invoice.due_on))
        if bucket is None:
            continue
        bucket[0] += 1
        bucket[1] += invoice.due_cents
    return [
        ExpectedWeek(week_start=week, invoices=counts[0], expected_cents=counts[1])
        for week, counts in sorted(weeks.items())
    ]
