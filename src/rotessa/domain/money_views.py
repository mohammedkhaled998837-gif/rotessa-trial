"""The money reports read on another axis: a month instead of a week, a client
instead of a funder.

Every report beside this one groups its rows one way, because that was the question
it was written for. The same rows grouped another way are a different question about
the same money, and they belong here rather than in a module that has reached the
size this repository allows a file to hold.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.domain import cash as cash_rules
from rotessa.domain import collection_reports, money_groups, money_reports
from rotessa.domain import instalments as instalment_rules
from rotessa.domain import refunds as refund_rules
from rotessa.errors import InputError
from rotessa.store import billing as billing_store
from rotessa.store import credits as credit_store
from rotessa.store import payments as payment_store
from rotessa.store import refunds as refund_store
from rotessa.store import retention as retention_store
from rotessa.store.database import Database


def _check_window(start: date, end: date) -> None:
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )


def _month_start(day: date) -> date:
    return day.replace(day=1)


def _next_month(day: date) -> date:
    if day.month == 12:
        return date(day.year + 1, 1, 1)
    return date(day.year, day.month + 1, 1)


@dataclass(frozen=True, slots=True)
class CashMonth:
    """One month of money: what was asked for, what arrived, what went back."""

    month_start: date
    invoiced_cents: int
    received_cents: int
    refunded_cents: int

    @property
    def net_cents(self) -> int:
        return self.received_cents - self.refunded_cents


def cash_by_month(database: Database, *, start: date, end: date) -> list[CashMonth]:
    """The weekly cash view read a month at a time.

    A month is the unit a board reads and a bank statement is reconciled against, so
    the same three movements are offered in it. The movements are the ones the weekly
    view counts, read from the same stores, so the two cannot disagree about a month
    they both cover; only the buckets differ.
    """
    _check_window(start, end)
    months: dict[date, list[int]] = {}
    first = _month_start(start)
    while first <= end:
        months[first] = [0, 0, 0]
        first = _next_month(first)
    for invoice in billing_store.list_invoices(database):
        if invoice.issued_on is None or invoice.state.value == "void":
            continue
        bucket = months.get(_month_start(invoice.issued_on))
        if bucket is not None:
            bucket[0] += invoice.total_cents
    for row in payment_store.received_between(database, start=start, end=end):
        bucket = months.get(_month_start(date.fromisoformat(str(row["day_on"]))))
        if bucket is not None:
            bucket[1] += int(str(row["amount"]))
    for row in refund_store.sent_between(database, start=start, end=end):
        bucket = months.get(_month_start(date.fromisoformat(str(row["day_on"]))))
        if bucket is not None:
            bucket[2] += int(str(row["amount"]))
    return [
        CashMonth(
            month_start=month,
            invoiced_cents=amounts[0],
            received_cents=amounts[1],
            refunded_cents=amounts[2],
        )
        for month, amounts in sorted(months.items())
    ]


def _group_by_funder(pairs: list[tuple[str, int]]) -> list[money_groups.FunderTotal]:
    """Add amounts up per funder, biggest first, the way the other views order them."""
    totals: dict[str, list[int]] = {}
    for reference, amount in pairs:
        entry = totals.setdefault(reference, [0, 0])
        entry[0] += 1
        entry[1] += amount
    return [
        money_groups.FunderTotal(
            funder_reference=reference, lines=counts[0], amount_cents=counts[1]
        )
        for reference, counts in sorted(totals.items(), key=lambda item: (-item[1][1], item[0]))
    ]


def instalments_by_funder(database: Database, *, as_of: date) -> list[money_groups.FunderTotal]:
    """The instalments that have come due, added up per funder.

    ``report instalments`` lists the parts one by one, which is what somebody
    collecting needs. A funder that has let a schedule slip is a phone call, and this
    is the list that says who that is.
    """
    rows = instalment_rules.due(database, as_of=as_of)
    return _group_by_funder([(row.funder_reference, row.amount_cents) for row in rows])


def refunds_by_funder(
    database: Database, *, start: date, end: date
) -> list[money_groups.FunderTotal]:
    """The money sent back in a period, added up per funder.

    Returns are usually reviewed by reason, which ``report refunds --by-reason``
    answers. This is the other half of the same review: which funder keeps sending
    money back, and how much of the period it was.
    """
    _check_window(start, end)
    rows = refund_rules.refunds_in_period(database, start=start, end=end)
    return _group_by_funder([(row.funder_reference, row.amount_cents) for row in rows])


def write_offs_by_funder(
    database: Database, *, start: date, end: date
) -> list[money_groups.FunderTotal]:
    """The balances given up on in a period, added up per funder.

    A write-off is a decision, and a funder that keeps appearing here is a contract
    problem rather than a collections one.
    """
    _check_window(start, end)
    rows = collection_reports.write_offs(database, start=start, end=end)
    return _group_by_funder([(row.funder_reference, row.amount_cents) for row in rows])


def credits_by_reason(
    database: Database, *, start: date, end: date
) -> list[money_groups.ReasonTotal]:
    """Why claims were reduced in a period, added up by the reason recorded.

    A credit note is a correction, and the reason on it is the correction's own
    account of itself: three visits cancelled, a rate applied to the wrong week. Added
    up by reason, a period of corrections says what keeps going wrong rather than
    which invoices it went wrong on.
    """
    _check_window(start, end)
    rows = credit_store.between(database, start=start, end=end)
    return money_groups.group_by_reason(
        (row.reason.strip().casefold(), row.amount_cents) for row in rows
    )


def credits_by_month(
    database: Database, *, start: date, end: date
) -> list[money_groups.MonthTotal]:
    """The credits of a period month by month, which is how a trend is read.

    A month that credits more than the months around it is a month where something
    changed - a new rate, a new client, a funder reading the invoices closely.
    """
    _check_window(start, end)
    rows = credit_store.between(database, start=start, end=end)
    return money_groups.group_by_month((row.issued_on, row.amount_cents) for row in rows)


def write_offs_by_month(
    database: Database, *, start: date, end: date
) -> list[money_groups.MonthTotal]:
    """The balances given up on, month by month.

    A write-off is a decision taken by somebody, so a month that carries more of them
    than its neighbours is a month where a conversation happened. Read as a list they
    are one at a time; read by month they are a trend.
    """
    _check_window(start, end)
    rows = collection_reports.write_offs(database, start=start, end=end)
    return money_groups.group_by_month((row.written_off_on, row.amount_cents) for row in rows)


def refunds_by_month(
    database: Database, *, start: date, end: date
) -> list[money_groups.MonthTotal]:
    """The money sent back, month by month, on the same rule as the rest."""
    _check_window(start, end)
    rows = refund_rules.refunds_in_period(database, start=start, end=end)
    return money_groups.group_by_month((row.refunded_on, row.amount_cents) for row in rows)


def cash_by_funder(database: Database, *, start: date, end: date) -> list[money_groups.FunderTotal]:
    """The money that arrived in a period, added up per funder.

    The weekly view answers when it came and the monthly one answers how the month
    went. This answers who paid, which is the version a funder query is answered with
    and the first thing read when a month comes in short.
    """
    _check_window(start, end)
    return [
        money_groups.FunderTotal(
            funder_reference=str(row["funder"]),
            lines=int(str(row["payments"])),
            amount_cents=int(str(row["amount"])),
        )
        for row in payment_store.received_by_funder(database, start=start, end=end)
    ]


def expected_by_month(
    database: Database, *, start: date, end: date, funder_reference: str | None = None
) -> list[money_groups.MonthTotal]:
    """What should arrive in the window, added up by the month it falls due.

    The weekly forecast is the one to plan a rota around; the monthly one is the one
    to plan a quarter around, and it is the same invoices counted the same way.
    """
    _check_window(start, end)
    rows = cash_rules.due_in_window(
        database, start=start, end=end, funder_reference=funder_reference
    )
    return money_groups.group_by_month((row.due_on, row.due_cents) for row in rows)


def instalments_by_month(database: Database, *, as_of: date) -> list[money_groups.MonthTotal]:
    """The instalments that have come due, added up by the month they were due."""
    rows = instalment_rules.due(database, as_of=as_of)
    return money_groups.group_by_month((row.due_on, row.amount_cents) for row in rows)


def disputes_by_funder(
    database: Database, *, as_of: date, funder_reference: str | None = None
) -> list[money_groups.FunderTotal]:
    """The money held in open disputes, added up per funder.

    The age bands say how long the arguments have been open; this says who is holding
    the money, which is the call to make when the backlog is worked.
    """
    rows = money_reports.open_disputes(database, as_of=as_of, funder_reference=funder_reference)
    return _group_by_funder([(row.funder_reference, row.amount_cents) for row in rows])


def interest_by_funder(
    database: Database, *, as_of: date, rate_bp: int, funder_reference: str | None = None
) -> list[money_groups.FunderTotal]:
    """The interest accrued on late invoices, added up per funder.

    Interest is charged against the funder who owes the money, so a per-funder figure
    is what goes on the letter; the report itself lists the invoices it came from.
    """
    rows = collection_reports.late_interest(
        database, as_of=as_of, rate_bp=rate_bp, funder_reference=funder_reference
    )
    return _group_by_funder([(row.funder_reference, row.interest_cents) for row in rows])


def credits_by_funder(
    database: Database, *, start: date, end: date
) -> list[money_groups.FunderTotal]:
    """The corrections of a period, added up per funder.

    A funder whose invoices keep being corrected is a billing problem rather than a
    collections one, and this is the line that says so.
    """
    _check_window(start, end)
    return [
        money_groups.FunderTotal(
            funder_reference=str(row["funder"]),
            lines=int(str(row["notes"])),
            amount_cents=int(str(row["amount"])),
        )
        for row in credit_store.between_by_funder(database, start=start, end=end)
    ]


def unfunded_by_month(
    database: Database, *, start: date, end: date
) -> list[money_groups.MonthTotal]:
    """The care given beyond a cap, added up by the month of the invoice period.

    The per-funder figure says whose cap is too low and the per-client one says whose
    plan to change. This says whether it is getting worse, which is the question a
    contract review starts with.
    """
    _check_window(start, end)
    lines = money_groups.unfunded_lines(database, start=start, end=end)
    return money_groups.group_by_month((line.period_start, line.minutes) for line in lines)


def chases_by_month(
    database: Database, *, as_of: date, quiet_days: int, funder_reference: str | None = None
) -> list[money_groups.MonthTotal]:
    """The invoices to chase, added up by the month they fell due.

    Which month a chase belongs to is the month the money was due rather than the
    month somebody noticed, because that is the month whose collection failed.
    """
    rows = collection_reports.chases_due(
        database, as_of=as_of, quiet_days=quiet_days, funder_reference=funder_reference
    )
    return money_groups.group_by_month((row.due_on, row.due_cents) for row in rows)


def retention_by_funder(database: Database, *, as_of: date) -> list[money_groups.FunderTotal]:
    """The retention still held, added up per funder.

    The age bands say how long the money has waited; this says whose money it is, which
    is who to write to about releasing it. A void invoice holds nothing, and the store
    query leaves it out for every caller.
    """
    totals: dict[str, list[int]] = {}
    for row in retention_store.retained_held(database, as_of=as_of):
        entry = totals.setdefault(str(row["funder"]), [0, 0])
        entry[0] += 1
        entry[1] += int(str(row["retained_cents"]))
    return [
        money_groups.FunderTotal(
            funder_reference=reference, lines=counts[0], amount_cents=counts[1]
        )
        for reference, counts in sorted(totals.items(), key=lambda item: (-item[1][1], item[0]))
    ]


def disputes_by_month(
    database: Database, *, as_of: date, funder_reference: str | None = None
) -> list[money_groups.MonthTotal]:
    """The money held in open disputes, added up by the month it was opened.

    A backlog has an intake as well as an age: this says which months the arguments
    came in, which is the difference between a backlog being worked and one being fed.
    """
    rows = money_reports.open_disputes(database, as_of=as_of, funder_reference=funder_reference)
    return money_groups.group_by_month((row.opened_on, row.amount_cents) for row in rows)


def retention_by_month(
    database: Database, *, start: date, end: date
) -> list[money_groups.MonthTotal]:
    """The retention taken off invoices, by the month they were issued.

    The window is the invoices' own issue dates, so a month that retained more than its
    neighbours is a month of heavier billing rather than a change in the rate.
    """
    _check_window(start, end)
    return money_groups.group_by_month(
        (date.fromisoformat(str(row["issued_on"])), int(str(row["retained_cents"])))
        for row in retention_store.retained_between(database, start=start, end=end)
    )


def interest_by_month(
    database: Database, *, as_of: date, rate_bp: int, funder_reference: str | None = None
) -> list[money_groups.MonthTotal]:
    """The interest accrued on late invoices, by the month the money was due.

    A month that carries more accrued interest than its neighbours is a month whose
    invoices were left unpaid longest, which is where the letters should start.
    """
    rows = collection_reports.late_interest(
        database, as_of=as_of, rate_bp=rate_bp, funder_reference=funder_reference
    )
    return money_groups.group_by_month((row.due_on, row.interest_cents) for row in rows)
