"""The money that arrived before the invoice it is against was issued.

Money keyed against an invoice that did not exist yet is either a payment put on the wrong
invoice or an issue date recorded later than the invoice went out. Either way the cash arrives
before the claim: the ageing report has nothing to age it against, the funder's statement and the
invoice history disagree by a few days, and the quarter-end reconciliation turns up a payment nobody
can place.

A payment counts when it was received in the window and its invoice was issued after that day.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.errors import InputError
from rotessa.store import coerce
from rotessa.store import payments as payment_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class PaymentBeforeIssue:
    """One payment received before its invoice existed."""

    payment_id: str
    invoice_reference: str
    funder_reference: str
    received_on: date
    issued_on: date
    amount_cents: int

    @property
    def days_early(self) -> int:
        return (self.issued_on - self.received_on).days


@dataclass(frozen=True, slots=True)
class PaymentBeforeIssueReport:
    """Every such payment, the earliest first."""

    rows: tuple[PaymentBeforeIssue, ...]

    @property
    def payments(self) -> int:
        return len(self.rows)

    @property
    def amount_cents(self) -> int:
        return sum(row.amount_cents for row in self.rows)


def payment_before_issue(database: Database, *, start: date, end: date) -> PaymentBeforeIssueReport:
    """Which payments in the window arrived before their invoice was issued."""
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    rows = [
        PaymentBeforeIssue(
            payment_id=str(row["payment_id"]),
            invoice_reference=str(row["number"]),
            funder_reference=str(row["funder"]),
            received_on=coerce.day(str(row["received_on"]), column="payments.received_on"),
            issued_on=coerce.day(str(row["issued_on"]), column="invoices.issued_on"),
            amount_cents=int(str(row["amount"])),
        )
        for row in payment_store.taken_before_issue(database, start=start, end=end)
    ]
    return PaymentBeforeIssueReport(rows=tuple(rows))
