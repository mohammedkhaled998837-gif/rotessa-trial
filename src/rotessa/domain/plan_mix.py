"""What the agency is contracted to deliver, by the kind of care.

The task mix report says what the delivered care consisted of, which is the past. The plans
say what the agency has promised, which is the work it has to staff: how many visits a week
the plans ask for, how many hours, and how much of it is personal care rather than prompts
and company.

A task that is a third of the plan hours is a third of the rota, and it is the number to
look at before quoting for a new client. Minutes are counted per plan week, so a plan with
two visits on a Monday contributes both.
"""

from __future__ import annotations

from dataclasses import dataclass

from rotessa.specs.enums import ClientStatus
from rotessa.store import parties as client_store
from rotessa.store import plans as plan_store
from rotessa.store.database import Database

#: What a plan line with nothing in its task column is called.
NO_TASK = "not recorded"


@dataclass(frozen=True, slots=True)
class TaskDemand:
    """One kind of care, the clients whose plans ask for it, and the week it adds up to."""

    task: str
    clients: int
    visits_a_week: int
    minutes_a_week: int


@dataclass(frozen=True, slots=True)
class PlanMix:
    """The active plans' week, the largest task first."""

    tasks: tuple[TaskDemand, ...]

    @property
    def visits_a_week(self) -> int:
        return sum(task.visits_a_week for task in self.tasks)

    @property
    def minutes_a_week(self) -> int:
        return sum(task.minutes_a_week for task in self.tasks)


def plan_mix(database: Database) -> PlanMix:
    """The weekly demand of every active plan, by the kind of care it asks for."""
    clients: dict[str, set[str]] = {}
    visits: dict[str, int] = {}
    minutes: dict[str, int] = {}
    for client in client_store.list_clients(database, status=ClientStatus.ACTIVE):
        plan = plan_store.active_plan_for(database, client.id)
        if plan is None:
            continue
        for line in plan_store.plan_visits_for(database, plan.id):
            task = line.task.strip() or NO_TASK
            clients.setdefault(task, set()).add(client.id)
            visits[task] = visits.get(task, 0) + 1
            minutes[task] = minutes.get(task, 0) + line.duration_minutes
    return PlanMix(
        tasks=tuple(
            TaskDemand(
                task=task,
                clients=len(clients[task]),
                visits_a_week=visits[task],
                minutes_a_week=minutes[task],
            )
            for task in sorted(minutes, key=lambda name: (-minutes[name], name))
        )
    )
