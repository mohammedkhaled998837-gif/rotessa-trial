"""What the delivered care consisted of, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing
from rotessa.cli.render.collection import csv_text
from rotessa.domain.task_mix import TaskMix


def task_mix_text(mix: TaskMix) -> str:
    """Each task with the care it took, biggest first, and the window underneath."""
    body = listing(
        mix.tasks,
        "No care was delivered in the window.",
        ["Task", "Visits", "Minutes", "Share"],
        lambda task: [
            task.task,
            str(task.visits),
            str(task.minutes),
            f"{task.share_bp / 100:.1f}%",
        ],
    )
    return f"{body}\n  {mix.visits} visits, {mix.minutes} minutes delivered"


def task_mix_csv(mix: TaskMix) -> str:
    """The same rows as a file, one task each."""
    return csv_text(
        ["task", "visits", "minutes", "share_percent"],
        [
            [task.task, str(task.visits), str(task.minutes), f"{task.share_bp / 100:.2f}"]
            for task in mix.tasks
        ],
    )
