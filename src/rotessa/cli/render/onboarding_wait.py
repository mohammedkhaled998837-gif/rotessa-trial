"""How long clients wait for their first visit, as a table and as a file."""

from __future__ import annotations

from collections.abc import Sequence

from rotessa.cli.render.base import listing
from rotessa.cli.render.collection import csv_text
from rotessa.domain.onboarding_wait import OnboardingWait


def onboarding_wait_text(rows: Sequence[OnboardingWait]) -> str:
    """Each client's plan start, first visit and wait, the longest first."""
    body = listing(
        rows,
        "No plan has started yet.",
        ["Client", "Name", "Plan started", "First visit", "Days"],
        lambda row: [
            row.client_reference,
            row.client_name,
            row.plan_started_on.isoformat(),
            "not yet" if row.first_visit_on is None else row.first_visit_on.isoformat(),
            "-" if row.waiting_days is None else str(row.waiting_days),
        ],
    )
    waiting = sum(1 for row in rows if row.still_waiting)
    return f"{body}\n  {waiting} clients still waiting for a first visit"


def onboarding_wait_csv(rows: Sequence[OnboardingWait]) -> str:
    """The same rows as a file, one client each."""
    return csv_text(
        ["client", "name", "plan_started", "first_visit", "waiting_days"],
        [
            [
                row.client_reference,
                row.client_name,
                row.plan_started_on.isoformat(),
                "" if row.first_visit_on is None else row.first_visit_on.isoformat(),
                "" if row.waiting_days is None else str(row.waiting_days),
            ]
            for row in rows
        ],
    )
