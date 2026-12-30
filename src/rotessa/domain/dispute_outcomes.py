"""What the arguments came to: the disputes a period settled, and how they ended.

An open-dispute report says what a funder is holding back right now, and an ageing
report says how long the arguments have been running. Neither says how they end, which
is the question a funder's contract manager asks at a review: are we conceding what
they query, or are we holding the line, and how long does it take either way.

A settlement is counted in the month it was decided, not the month it opened, so a
period's outcomes are the decisions that period made.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.errors import InputError
from rotessa.store import billing as billing_store
from rotessa.store import disputes as dispute_store
from rotessa.store import parties as party_store
from rotessa.store.database import Database

ACCEPTED = "accepted"
REJECTED = "rejected"


@dataclass(frozen=True, slots=True)
class SettledDispute:
    """One argument that ended, with what was argued and how long it took."""

    invoice_number: str
    funder_reference: str
    amount_cents: int
    opened_on: date
    resolved_on: date
    outcome: str
    reason: str

    @property
    def days_open(self) -> int:
        return (self.resolved_on - self.opened_on).days

    @property
    def conceded(self) -> bool:
        """Whether the funder's query was accepted, which is money given up."""
        return self.outcome == ACCEPTED


@dataclass(frozen=True, slots=True)
class DisputeOutcome:
    """A period's settlements: what was conceded, what was held, and how long it took."""

    accepted_cents: int
    rejected_cents: int
    accepted_count: int
    rejected_count: int
    days_open_total: int

    @property
    def settled_count(self) -> int:
        return self.accepted_count + self.rejected_count

    @property
    def average_days_open(self) -> int:
        """How long an argument takes to end, rounded down to whole days."""
        if self.settled_count == 0:
            return 0
        return self.days_open_total // self.settled_count

    @property
    def conceded_bp(self) -> int:
        """What was conceded as a share of everything argued, in basis points."""
        argued = self.accepted_cents + self.rejected_cents
        if argued <= 0:
            return 0
        return (self.accepted_cents * 10_000) // argued


@dataclass(frozen=True, slots=True)
class FunderOutcome:
    """One funder's settlements, the same way round."""

    funder_reference: str
    accepted_cents: int
    rejected_cents: int
    settled_count: int
    days_open_total: int

    @property
    def average_days_open(self) -> int:
        if self.settled_count == 0:
            return 0
        return self.days_open_total // self.settled_count


def settled(
    database: Database, *, start: date, end: date, funder_reference: str | None = None
) -> list[SettledDispute]:
    """Every dispute decided in the window, with the funder it belongs to."""
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    wanted = funder_reference.strip().upper() if funder_reference else None
    rows: list[SettledDispute] = []
    for dispute in dispute_store.settled_between(database, start=start, end=end):
        invoice = billing_store.get_invoice(database, dispute.invoice_id)
        funder = party_store.get_funder(database, invoice.funder_id)
        if wanted is not None and funder.reference != wanted:
            continue
        if dispute.resolved_on is None or dispute.outcome is None:
            continue
        rows.append(
            SettledDispute(
                invoice_number=invoice.number,
                funder_reference=funder.reference,
                amount_cents=dispute.amount_cents,
                opened_on=dispute.opened_on,
                resolved_on=dispute.resolved_on,
                outcome=dispute.outcome,
                reason=dispute.reason,
            )
        )
    return rows


def summarise(rows: list[SettledDispute]) -> DisputeOutcome:
    """The period's settlements added up, with the two sides kept apart."""
    accepted = [row for row in rows if row.conceded]
    rejected = [row for row in rows if not row.conceded]
    return DisputeOutcome(
        accepted_cents=sum(row.amount_cents for row in accepted),
        rejected_cents=sum(row.amount_cents for row in rejected),
        accepted_count=len(accepted),
        rejected_count=len(rejected),
        days_open_total=sum(row.days_open for row in rows),
    )


def by_funder(rows: list[SettledDispute]) -> list[FunderOutcome]:
    """The same settlements split by funder, the biggest argument first.

    A total says whether the agency holds the line; a per-funder figure says which
    contract manager is querying everything, which is the conversation that changes
    something.
    """
    totals: dict[str, list[int]] = {}
    for row in rows:
        entry = totals.setdefault(row.funder_reference, [0, 0, 0, 0])
        if row.conceded:
            entry[0] += row.amount_cents
        else:
            entry[1] += row.amount_cents
        entry[2] += 1
        entry[3] += row.days_open
    return [
        FunderOutcome(
            funder_reference=reference,
            accepted_cents=amounts[0],
            rejected_cents=amounts[1],
            settled_count=amounts[2],
            days_open_total=amounts[3],
        )
        for reference, amounts in sorted(
            totals.items(), key=lambda item: (-(item[1][0] + item[1][1]), item[0])
        )
    ]
