"""Check funded charges, legacy daily pricing and uncharged minutes."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.domain.funding import charge_for, effective_rate
from rotessa.domain.invoice_history_rates import legacy_charge
from rotessa.store import billing_reports
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class LineAmountMismatch:
    """One line whose money disagrees with its own arithmetic."""

    line_id: str
    number: str
    funder_reference: str
    client_reference: str
    minutes: int
    rate_cents: int
    amount_cents: int

    expected_cents: int

    @property
    def difference_cents(self) -> int:
        return self.amount_cents - self.expected_cents


@dataclass(frozen=True, slots=True)
class LineAmountMismatchReport:
    """Every such line."""

    rows: tuple[LineAmountMismatch, ...]

    @property
    def lines(self) -> int:
        return len(self.rows)

    @property
    def over_cents(self) -> int:
        return sum(row.difference_cents for row in self.rows if row.difference_cents > 0)

    @property
    def short_cents(self) -> int:
        return -sum(row.difference_cents for row in self.rows if row.difference_cents < 0)


def invoice_line_amount_mismatch(
    database: Database, *, start: date, end: date
) -> LineAmountMismatchReport:
    """Which invoice lines do not match their own minutes at their rate."""
    rows = []
    for row in billing_reports.line_amount_against_its_rate(database, start=start, end=end):
        expected = charge_for(row["minutes"], row["rate_cents"]) if row["funded"] else 0
        if row["funded"] and row["client_id"]:
            old = legacy_charge(
                database,
                row["invoice_id"],
                row["client_id"],
                row["funder_id"],
                date.fromisoformat(row["period_start"]),
                row["minutes"],
            )
            if (
                old is not None
                and effective_rate(row["minutes"], old, fallback_cents=0) == row["rate_cents"]
            ):
                expected = old
        if expected != row["amount"]:
            rows.append(
                LineAmountMismatch(
                    line_id=row["line_id"],
                    number=row["number"],
                    funder_reference=row["funder"],
                    client_reference=row["client_reference"],
                    minutes=row["minutes"],
                    rate_cents=row["rate_cents"],
                    amount_cents=row["amount"],
                    expected_cents=expected,
                )
            )
    return LineAmountMismatchReport(rows=tuple(rows))
