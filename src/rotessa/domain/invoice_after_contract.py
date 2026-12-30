"""Invoices billing a period the contract no longer covered.

When a contract is served notice it has an end day. An invoice issued afterwards can still bill
a whole period, because the invoice period comes from the month rather than from the contract, so
a final invoice can quietly bill weeks nobody is paying for.

The report reads the invoice period against the contract's end day: a period that starts after
the end is entirely unfunded, and a period that straddles it bills some days the contract covers
and some it does not. Both are worth knowing before the invoice goes out, and the difference
between them is what decides whether it is a correction or a cancellation.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.store import billing_reports
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class InvoiceAfterContract:
    """One invoice whose period runs past the end of the contract that funds it."""

    invoice_id: str
    number: str
    funder_reference: str
    state: str
    period_start: date
    period_end: date
    ends_on: date
    total_cents: int

    @property
    def days_after(self) -> int:
        """How many days of the period fall after the contract ended."""
        return (self.period_end - max(self.period_start, self.ends_on)).days

    @property
    def wholly_unfunded(self) -> bool:
        return self.period_start > self.ends_on


@dataclass(frozen=True, slots=True)
class InvoiceAfterContractReport:
    """Every such invoice in a window, wholly unfunded ones first."""

    rows: tuple[InvoiceAfterContract, ...]

    @property
    def invoices(self) -> int:
        return len(self.rows)

    @property
    def wholly_unfunded(self) -> int:
        return sum(1 for row in self.rows if row.wholly_unfunded)

    @property
    def total_cents(self) -> int:
        return sum(row.total_cents for row in self.rows)


def invoices_after_contract(
    database: Database, *, start: date, end: date
) -> InvoiceAfterContractReport:
    """Which invoices bill a period their contract no longer covers."""
    rows = [
        InvoiceAfterContract(
            invoice_id=str(row["invoice_id"]),
            number=str(row["number"]),
            funder_reference=str(row["funder"]),
            state=str(row["state"]),
            period_start=date.fromisoformat(str(row["period_start"])),
            period_end=date.fromisoformat(str(row["period_end"])),
            ends_on=date.fromisoformat(str(row["ends_on"])),
            total_cents=int(row["total_cents"]),
        )
        for row in billing_reports.invoices_past_contract_end(database, start=start, end=end)
    ]
    rows.sort(
        key=lambda row: (not row.wholly_unfunded, -row.total_cents, row.period_start, row.number)
    )
    return InvoiceAfterContractReport(rows=tuple(rows))
