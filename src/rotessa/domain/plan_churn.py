"""How often a client's care is rewritten, and which clients it keeps happening to.

A reviews report says which plans are due and an access report says who has a door note;
neither says how much the plans themselves move. Every version of a plan is a rewrite:
somebody decided the care was not right as written. One rewrite is a change of need; three
in a quarter is either a client whose needs are not settling or a plan that was written
badly the first time, and both are worth seeing before they are a complaint.

The window is the day each version starts, so a plan rewritten in April belongs to April
even if the version before it ran for a year.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.errors import InputError
from rotessa.store import parties as party_store
from rotessa.store import plans as plan_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class ClientChurn:
    """One client's plan versions in the window, and the last day one of them started."""

    client_reference: str
    versions: int
    last_starts_on: date


@dataclass(frozen=True, slots=True)
class PlanChurn:
    """A window's plan rewrites: how many versions, and who they belong to."""

    versions: int
    clients: int
    rewritten: tuple[ClientChurn, ...]

    @property
    def rewrite_bp(self) -> int:
        """The share of the window's versions that were rewrites, in basis points.

        Every client's first version in the window is the plan they arrived with or the
        one that was already running; every version after it is a rewrite.
        """
        if self.versions == 0:
            return 0
        return ((self.versions - self.clients) * 10_000) // self.versions


def plan_churn(database: Database, *, start: date, end: date) -> PlanChurn:
    """Every plan version that starts in the window, split by the client it belongs to."""
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    versions: dict[str, list[date]] = {}
    for plan in plan_store.plans_starting_between(database, start=start, end=end):
        versions.setdefault(plan.client_id, []).append(plan.starts_on)
    rewritten: list[ClientChurn] = []
    for client_id, starts in versions.items():
        client = party_store.get_client(database, client_id)
        rewritten.append(
            ClientChurn(
                client_reference=client.reference,
                versions=len(starts),
                last_starts_on=max(starts),
            )
        )
    return PlanChurn(
        versions=sum(row.versions for row in rewritten),
        clients=len(rewritten),
        rewritten=tuple(sorted(rewritten, key=lambda row: (-row.versions, row.client_reference))),
    )
