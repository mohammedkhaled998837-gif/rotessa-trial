"""The figures a board reads: the margin, the collection rate, the exposure.

These are not views of one report the way the module beside them is: each combines two
or three of them into a number somebody is judged on. They live apart because a figure
with a denominator has to say what the denominator is, and that is easier to keep
straight in a file that holds only figures.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.domain import collection_reports, money_reports
from rotessa.domain.money_views import _check_window, _month_start, cash_by_month
from rotessa.store import billing as billing_store
from rotessa.store import billing_reports
from rotessa.store import pay_lines as pay_line_store
from rotessa.store import payments as payment_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class CollectionRate:
    """How much of one funder's billing for a period has been collected."""

    funder_reference: str
    invoices: int
    invoiced_cents: int
    collected_cents: int

    @property
    def rate_bp(self) -> int:
        """The share collected, in basis points, so no float ever touches it."""
        if self.invoiced_cents <= 0:
            return 0
        return (self.collected_cents * 10_000) // self.invoiced_cents


def collection_rate(database: Database, *, start: date, end: date) -> list[CollectionRate]:
    """The share of a period's billing that has been collected, per funder.

    The window is the invoices' own issue dates and the payments are counted whenever
    they arrived, because the question is how much of that month's billing came in, not
    how much arrived inside that month. A funder who pays late still scores here; that
    is what the days-to-pay report is for.
    """
    _check_window(start, end)
    return [
        CollectionRate(
            funder_reference=str(row["funder"]),
            invoices=int(str(row["invoices"])),
            invoiced_cents=int(str(row["invoiced"])),
            collected_cents=int(str(row["collected"])),
        )
        for row in payment_store.collected_against_issued(database, start=start, end=end)
    ]


@dataclass(frozen=True, slots=True)
class CashGap:
    """One month's billing, what arrived against it, and the gap between them."""

    month_start: date
    invoiced_cents: int
    received_cents: int

    @property
    def gap_cents(self) -> int:
        return self.invoiced_cents - self.received_cents


def cash_gap(database: Database, *, start: date, end: date) -> list[CashGap]:
    """Month by month, what was billed against what arrived.

    The cash view reports the two movements and leaves the subtraction to the reader.
    The subtraction is the working-capital question: a month that billed more than it
    collected is a month the agency funded, and a run of them is a business problem.
    """
    _check_window(start, end)
    months = cash_by_month(database, start=start, end=end)
    return [
        CashGap(
            month_start=month.month_start,
            invoiced_cents=month.invoiced_cents,
            received_cents=month.received_cents,
        )
        for month in months
    ]


def collection_rate_by_month(database: Database, *, start: date, end: date) -> list[CollectionRate]:
    """The collection rate of each month's billing, in the month it was billed.

    The per-funder figure says who pays; this says whether the agency is getting better
    at collecting, which is the trend a finance meeting watches.
    """
    _check_window(start, end)
    return [
        CollectionRate(
            funder_reference=str(row["month"]),
            invoices=int(str(row["invoices"])),
            invoiced_cents=int(str(row["invoiced"])),
            collected_cents=int(str(row["collected"])),
        )
        for row in payment_store.collected_by_issue_month(database, start=start, end=end)
    ]


@dataclass(frozen=True, slots=True)
class MarginMonth:
    """One month's billing, the care it cost to deliver, and what was left."""

    month_start: date
    revenue_cents: int
    cost_cents: int

    @property
    def margin_cents(self) -> int:
        return self.revenue_cents - self.cost_cents

    @property
    def margin_bp(self) -> int:
        """The margin as a share of revenue, in basis points, with no float involved."""
        if self.revenue_cents <= 0:
            return 0
        return (self.margin_cents * 10_000) // self.revenue_cents


def margin_by_month(database: Database, *, start: date, end: date) -> list[MarginMonth]:
    """Billing against the pay it took to deliver it, month by month.

    Both sides are grouped by the month of the period they cover rather than the month
    they were written, because a month's margin is about the care delivered in it: an
    invoice issued late still belongs to the month it bills for.

    The cost is what the pay runs cost for the same periods, which is the whole agency's
    pay. It is a margin on the business, not on one funder: the pay lines name carers
    rather than funders, and splitting them by funder would be an allocation rather
    than a fact.
    """
    _check_window(start, end)
    revenue: dict[date, int] = {}
    for invoice in billing_store.list_invoices(database):
        if invoice.state.value == "void":
            continue
        if invoice.period_start < start or invoice.period_end > end:
            continue
        month = _month_start(invoice.period_start)
        revenue[month] = revenue.get(month, 0) + invoice.total_cents
    cost: dict[date, int] = {}
    for line in pay_line_store.pay_lines_in(database, start=start, end=end):
        month = _month_start(line.period_start)
        cost[month] = cost.get(month, 0) + line.amount_cents
    months = sorted(set(revenue) | set(cost))
    return [
        MarginMonth(
            month_start=month,
            revenue_cents=revenue.get(month, 0),
            cost_cents=cost.get(month, 0),
        )
        for month in months
    ]


@dataclass(frozen=True, slots=True)
class BadDebt:
    """What is at risk of never arriving, against what was billed to lose it from."""

    billed_cents: int
    written_off_cents: int
    disputed_cents: int
    overdue_cents: int

    @property
    def exposure_cents(self) -> int:
        """Everything that could still fail to arrive, counted once each."""
        return self.written_off_cents + self.disputed_cents + self.overdue_cents

    @property
    def share_bp(self) -> int:
        """The exposure as a share of the period's billing, in basis points."""
        if self.billed_cents <= 0:
            return 0
        return (self.exposure_cents * 10_000) // self.billed_cents


def bad_debt(database: Database, *, start: date, end: date, as_of: date) -> BadDebt:
    """What could still fail to arrive, against the billing it came out of.

    Three things are counted: balances already written off, money held in open disputes,
    and debt more than ninety days late. They are separate kinds of trouble and they are
    kept separate here, because a write-off is a decision, a dispute is an argument and
    old debt is a chase - but they share one denominator, which is the billing of the
    period, so the exposure reads as a share rather than as a number nobody can size.
    """
    _check_window(start, end)
    billed = billing_reports.billed_between(database, start=start, end=end)
    written_off = sum(
        row.amount_cents for row in collection_reports.write_offs(database, start=start, end=end)
    )
    disputed = sum(row.amount_cents for row in money_reports.open_disputes(database, as_of=as_of))
    overdue = sum(
        bucket.due_cents
        for bucket in money_reports.ageing(database, as_of=as_of)
        if bucket.label == "over 90 days"
    )
    return BadDebt(
        billed_cents=billed,
        written_off_cents=written_off,
        disputed_cents=disputed,
        overdue_cents=overdue,
    )


@dataclass(frozen=True, slots=True)
class FunderExposure:
    """What one funder could still fail to pay, split by the kind of trouble."""

    funder_reference: str
    written_off_cents: int
    disputed_cents: int
    overdue_cents: int

    @property
    def exposure_cents(self) -> int:
        return self.written_off_cents + self.disputed_cents + self.overdue_cents


def exposure_by_funder(
    database: Database, *, start: date, end: date, as_of: date
) -> list[FunderExposure]:
    """The same three kinds of trouble, split by the funder they belong to.

    A total says how exposed the agency is; a per-funder figure says which contract is
    the exposure, which is the conversation that changes something. The three kinds stay
    separate here too, because they are chased in three different ways.
    """
    _check_window(start, end)
    totals: dict[str, list[int]] = {}
    for written in collection_reports.write_offs(database, start=start, end=end):
        entry = totals.setdefault(written.funder_reference, [0, 0, 0])
        entry[0] += written.amount_cents
    for disputed in money_reports.open_disputes(database, as_of=as_of):
        entry = totals.setdefault(disputed.funder_reference, [0, 0, 0])
        entry[1] += disputed.amount_cents
    for invoice in billing_store.ageing(database, as_of=as_of):
        if (as_of - invoice.due_on).days <= 90:
            continue
        entry = totals.setdefault(invoice.funder_reference, [0, 0, 0])
        entry[2] += invoice.due_cents
    return [
        FunderExposure(
            funder_reference=reference,
            written_off_cents=amounts[0],
            disputed_cents=amounts[1],
            overdue_cents=amounts[2],
        )
        for reference, amounts in sorted(
            totals.items(),
            key=lambda item: (-sum(item[1]), item[0]),
        )
    ]
