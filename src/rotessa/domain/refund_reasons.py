"""What the agency sent back to funders, by the reason it wrote down, month by month.

The refund list shows what went back and the cash variance report shows what the bank did with it.
Neither groups the refunds by reason: money sent back for a double payment is a paperwork slip, and
money sent back because a funder disputed the hours is a rota problem. A total tells them apart.

Each reason is read against the month the money was sent back in, biggest first inside the month,
and the share is of that month's whole refund so growth shows even when the total is flat.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.errors import InputError
from rotessa.store import refunds as refund_store
from rotessa.store.coerce import day
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class RefundReason:
    """One reason's money in one month."""

    month_start: date
    reason: str
    refunds: int
    amount_cents: int
    month_total_cents: int

    @property
    def share(self) -> float:
        """This reason's part of the month's whole refund."""
        if self.month_total_cents == 0:
            return 0.0
        return self.amount_cents / self.month_total_cents


@dataclass(frozen=True, slots=True)
class RefundReasons:
    """Every month and reason with money against it."""

    rows: tuple[RefundReason, ...]

    @property
    def amount_cents(self) -> int:
        return sum(row.amount_cents for row in self.rows)

    @property
    def reasons(self) -> int:
        return len({row.reason for row in self.rows})


def _month_start(day: date) -> date:
    return day.replace(day=1)


def refund_reasons(database: Database, *, start: date, end: date) -> RefundReasons:
    """What went back to funders in each month, grouped by the reason written down."""
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    rows = refund_store.between_with_invoice(database, start=start, end=end)

    totals: dict[date, int] = {}
    counts: dict[tuple[date, str], list[int]] = {}
    for row in rows:
        month = _month_start(day(str(row["refunded_on"]), column="refunded_on"))
        amount = int(row["amount_cents"])
        totals[month] = totals.get(month, 0) + amount
        counts.setdefault((month, str(row["reason"])), []).append(amount)

    entries = [
        RefundReason(
            month_start=month,
            reason=reason,
            refunds=len(amounts),
            amount_cents=sum(amounts),
            month_total_cents=totals[month],
        )
        for (month, reason), amounts in counts.items()
    ]
    entries.sort(key=lambda row: (row.month_start, -row.amount_cents, row.reason))
    return RefundReasons(rows=tuple(entries))
