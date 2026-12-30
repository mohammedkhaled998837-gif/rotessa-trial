"""What moved the debt, month by month, and what it came to.

An ageing report says what is owed now; a cash report says what arrived. Neither
answers the question a month-end reconciliation starts with, which is why the
balance is what it is: five movements, each dated, rolled forward from an opening
figure. The closing figure of one month is the opening figure of the next, and the
last closing figure is what the funders owe at the end of the window.

A dispute does not appear here. It holds money back without changing what was
asked for, so it belongs with the arguments, and a ledger that quietly treated a
hold as a reduction would disagree with the invoice it names.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.errors import InputError
from rotessa.store import ledger
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class DebtMonth:
    """One month of the ledger: what was owed at its start and what moved."""

    month_start: date
    opening_cents: int
    invoiced_cents: int
    credited_cents: int
    received_cents: int
    refunded_cents: int
    written_off_cents: int

    @property
    def closing_cents(self) -> int:
        """What the funders owe at the end of the month, worked out the one way."""
        return (
            self.opening_cents
            + self.invoiced_cents
            - self.credited_cents
            - self.received_cents
            + self.refunded_cents
            - self.written_off_cents
        )


def _month_start(day: date) -> date:
    return day.replace(day=1)


def _next_month(day: date) -> date:
    if day.month == 12:
        return date(day.year + 1, 1, 1)
    return date(day.year, day.month + 1, 1)


def debt_movement(
    database: Database,
    *,
    start: date,
    end: date,
    funder_reference: str | None = None,
) -> list[DebtMonth]:
    """Every month in the window, with the five movements and the balance they leave.

    Months with nothing in them are kept: a month that disappears from a
    reconciliation is a month somebody has to explain, and the closing figure has
    to survive it unchanged.
    """
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    wanted = funder_reference.strip().upper() if funder_reference else None
    first = _month_start(start)
    rows = ledger.movements_between(database, start=first, end=end, funder_reference=wanted)
    by_month = {str(row["month"]): row for row in rows}
    opening = ledger.balance_before(database, day=first, funder_reference=wanted)
    months: list[DebtMonth] = []
    month = first
    while month <= end:
        row = by_month.get(month.isoformat()[:7])
        amounts = (
            [int(str(row[name])) for name in ledger.MOVEMENT_ORDER]
            if row is not None
            else [0] * len(ledger.MOVEMENT_ORDER)
        )
        entry = DebtMonth(
            month_start=month,
            opening_cents=opening,
            invoiced_cents=amounts[0],
            credited_cents=amounts[1],
            received_cents=amounts[2],
            refunded_cents=amounts[3],
            written_off_cents=amounts[4],
        )
        months.append(entry)
        opening = entry.closing_cents
        month = _next_month(month)
    return months


@dataclass(frozen=True, slots=True)
class FunderBalance:
    """What one funder owes at a moment, from the ledger's own movements."""

    funder_reference: str
    balance_cents: int


def balances_by_funder(database: Database, *, as_of: date) -> list[FunderBalance]:
    """The closing balance of the ledger, split by funder.

    The movement report rolls one balance forward; this says how it is spread, which
    is the first question after "what is the balance". It reads the same five
    movements, so the funders add up to the closing figure the report shows.
    """
    return [
        FunderBalance(funder_reference=str(row["funder"]), balance_cents=int(str(row["balance"])))
        for row in ledger.balances_by_funder(database, day=as_of)
    ]
