"""What the active plans ask for, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing
from rotessa.cli.render.collection import csv_text
from rotessa.domain.plan_mix import PlanMix


def plan_mix_text(mix: PlanMix) -> str:
    """Each kind of care the active plans ask for, the largest first."""
    body = listing(
        mix.tasks,
        "No active plan on the books.",
        ["Task", "Clients", "Visits a week", "Hours a week"],
        lambda row: [
            row.task,
            str(row.clients),
            str(row.visits_a_week),
            f"{row.minutes_a_week // 60}.{row.minutes_a_week % 60:02d}",
        ],
    )
    hours = f"{mix.minutes_a_week // 60}h {mix.minutes_a_week % 60:02d}m"
    return f"{body}\n  {mix.visits_a_week} visits a week, {hours} of contracted care"


def plan_mix_csv(mix: PlanMix) -> str:
    """The same rows as a file, one kind of care each."""
    return csv_text(
        ["task", "clients", "visits_a_week", "minutes_a_week"],
        [
            [row.task, str(row.clients), str(row.visits_a_week), str(row.minutes_a_week)]
            for row in mix.tasks
        ],
    )
