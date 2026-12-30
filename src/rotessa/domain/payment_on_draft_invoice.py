"""The payments received against an invoice that was still a draft.

A draft is an invoice the agency has not sent: the figures can still change, and the funder has
never seen it. Money received against one is money paid for a bill nobody was given, and the
receipt disappears from the ledger the moment the draft is rebuilt.

A payment counts when it was received in the window and its invoice is still a draft.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.store import payments as payment_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class PaymentOnDraft:
    """One receipt against a draft invoice."""

    payment_id: str
    number: str
    funder_reference: str
    amount_cents: int
    received_on: date


@dataclass(frozen=True, slots=True)
class PaymentOnDraftReport:
    """Every such receipt."""

    rows: tuple[PaymentOnDraft, ...]

    @property
    def payments(self) -> int:
        return len(self.rows)

    @property
    def amount_cents(self) -> int:
        return sum(row.amount_cents for row in self.rows)

    @property
    def funders(self) -> int:
        return len({row.funder_reference for row in self.rows})


def payment_on_draft_invoice(database: Database, *, start: date, end: date) -> PaymentOnDraftReport:
    """Which receipts landed on a draft invoice."""
    rows = [
        PaymentOnDraft(
            payment_id=str(row["payment_id"]),
            number=str(row["number"]),
            funder_reference=str(row["funder"]),
            amount_cents=int(row["amount"]),
            received_on=date.fromisoformat(str(row["received_on"])),
        )
        for row in payment_store.taken_on_draft_invoices(database, start=start, end=end)
    ]
    return PaymentOnDraftReport(rows=tuple(rows))
