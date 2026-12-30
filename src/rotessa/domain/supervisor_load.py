"""Who is holding the supervision conversations, and how many each of them holds.

The supervision report lists the carers whose conversation is missing or late, and the
trend says whether the agency is keeping up. Neither says who is doing the work. In a small
agency the answer is usually one manager, and when that manager is away the conversations
stop: a load that sits with one person is a risk the rota does not show.

The carers counted are the ones each supervisor actually spoke to in the window, not the
carers on their team, because the second number is not recorded anywhere.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.errors import InputError
from rotessa.store import supervisions as supervision_store
from rotessa.store.database import Database

#: What a supervision with nothing in its supervisor column is called.
UNRECORDED = "not recorded"


@dataclass(frozen=True, slots=True)
class SupervisorLoad:
    """One supervisor's conversations in the window and the carers they covered."""

    supervisor: str
    conversations: int
    carers: int


@dataclass(frozen=True, slots=True)
class SupervisorLoadReport:
    """A window's supervision, the busiest supervisor first."""

    supervisors: tuple[SupervisorLoad, ...]

    @property
    def conversations(self) -> int:
        return sum(row.conversations for row in self.supervisors)


def supervisor_load(database: Database, *, start: date, end: date) -> SupervisorLoadReport:
    """Every supervisor who held a conversation in the window, busiest first."""
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    held: dict[str, set[str]] = {}
    counts: dict[str, int] = {}
    for supervision in supervision_store.between(database, start=start, end=end):
        name = supervision.supervisor.strip() or UNRECORDED
        counts[name] = counts.get(name, 0) + 1
        held.setdefault(name, set()).add(supervision.carer_id)
    return SupervisorLoadReport(
        supervisors=tuple(
            SupervisorLoad(supervisor=name, conversations=count, carers=len(held[name]))
            for name, count in sorted(counts.items(), key=lambda item: (-item[1], item[0]))
        )
    )
