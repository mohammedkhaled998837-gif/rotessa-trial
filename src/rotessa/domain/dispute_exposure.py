"""
What is held in open queries, contract by contract. The dispute ageing report bands the open
queries by how long they have been open and the dispute share says what part of a funder's
billing is in an argument. Neither says what a contract is holding back today, which is the
figure a collection conversation starts with. A query is open while nothing has been
resolved against it, and the money is claimed and not owed until it settles, so it is cash
the agency has earned and cannot spend.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.store import billing as billing_store
from rotessa.store import disputes as dispute_store
from rotessa.store import parties as party_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class FunderExposure:
    """One contract's open queries and what they hold."""

    funder_reference: str
    disputes: int
    amount_cents: int
    oldest_days: int


@dataclass(frozen=True, slots=True)
class DisputeExposure:
    """Every contract holding money in a query, the most held first."""

    as_of: date
    rows: tuple[FunderExposure, ...]

    @property
    def amount_cents(self) -> int:
        return sum(row.amount_cents for row in self.rows)

    @property
    def disputes(self) -> int:
        return sum(row.disputes for row in self.rows)


def dispute_exposure(database: Database, *, as_of: date) -> DisputeExposure:
    """What each contract is holding in queries that have not settled."""
    funders: dict[str, str] = {}
    counted: dict[str, list[int]] = {}
    for dispute in dispute_store.open_disputes(database, as_of=as_of):
        reference = funders.get(dispute.invoice_id)
        if reference is None:
            invoice = billing_store.get_invoice(database, dispute.invoice_id)
            reference = party_store.get_funder(database, invoice.funder_id).reference
            funders[dispute.invoice_id] = reference
        running = counted.setdefault(reference, [0, 0, 0])
        running[0] += 1
        running[1] += dispute.amount_cents
        running[2] = max(running[2], (as_of - dispute.opened_on).days)
    rows = [
        FunderExposure(
            funder_reference=reference,
            disputes=disputes,
            amount_cents=amount,
            oldest_days=oldest,
        )
        for reference, (disputes, amount, oldest) in counted.items()
    ]
    return DisputeExposure(
        as_of=as_of,
        rows=tuple(sorted(rows, key=lambda row: (-row.amount_cents, row.funder_reference))),
    )
