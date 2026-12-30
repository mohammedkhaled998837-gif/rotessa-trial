"""What the delivered care consisted of: the tasks, and the share of the week each took.

A utilisation report says how many minutes a carer delivered and a funding report says
how many of them a cap paid for; neither says what the care actually was. The mix is
read for two reasons: a contract that turns out to be mostly one task is priced for the
wrong thing, and a task that is growing month on month is the one to look at before it
is a complaint.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.errors import InputError
from rotessa.store import visits as visit_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class TaskShare:
    """One task, the visits it took, and the part of the window's minutes it is."""

    task: str
    visits: int
    minutes: int
    share_bp: int


@dataclass(frozen=True, slots=True)
class TaskMix:
    """A window's delivered care, split by the task it was delivered for."""

    minutes: int
    visits: int
    tasks: tuple[TaskShare, ...]


def task_mix(database: Database, *, start: date, end: date) -> TaskMix:
    """The tasks delivered in the window, the biggest share of the care first.

    Only completed visits count: a visit that did not happen delivered no care, and a
    mix that counted the plan rather than the delivery would be a different report.
    """
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    totals: dict[str, list[int]] = {}
    for visit in visit_store.completed_between(database, start=start, end=end):
        delivered = (
            visit.minutes_delivered
            if visit.minutes_delivered is not None
            else visit.duration_minutes
        )
        entry = totals.setdefault(visit.task.strip() or "unspecified", [0, 0])
        entry[0] += 1
        entry[1] += delivered
    minutes = sum(counts[1] for counts in totals.values())
    tasks = tuple(
        TaskShare(
            task=task,
            visits=counts[0],
            minutes=counts[1],
            share_bp=(counts[1] * 10_000) // minutes if minutes > 0 else 0,
        )
        for task, counts in sorted(totals.items(), key=lambda item: (-item[1][1], item[0]))
    )
    return TaskMix(
        minutes=minutes,
        visits=sum(counts[0] for counts in totals.values()),
        tasks=tasks,
    )
