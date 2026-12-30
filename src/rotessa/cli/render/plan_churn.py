"""How often a client's care is rewritten, as a table and as a file."""

from __future__ import annotations

from collections.abc import Sequence

from rotessa.cli.render.base import listing
from rotessa.cli.render.collection import csv_text
from rotessa.domain.plan_churn import ClientChurn, PlanChurn


def plan_churn_text(churn: PlanChurn) -> str:
    """Each client's versions in the window, the most rewritten first."""
    body = listing(
        churn.rewritten,
        "No plans were written in the window.",
        ["Client", "Versions", "Last started"],
        lambda row: [row.client_reference, str(row.versions), row.last_starts_on.isoformat()],
    )
    return (
        f"{body}\n  {churn.versions} versions across {churn.clients} clients "
        f"({churn.rewrite_bp / 100:.1f}% rewrites)"
    )


def plan_churn_csv(rows: Sequence[ClientChurn]) -> str:
    """The same rows as a file, one client each."""
    return csv_text(
        ["client", "versions", "last_started"],
        [[row.client_reference, str(row.versions), row.last_starts_on.isoformat()] for row in rows],
    )
