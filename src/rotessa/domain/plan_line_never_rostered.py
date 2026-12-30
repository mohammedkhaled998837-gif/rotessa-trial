"""The care that was agreed in the plan and never put on the rota.

A plan line is the agreement that a visit happens on that weekday, in that window, for that long. If
no visit was ever generated from it inside a window that contains the weekday, the care was agreed
and never rostered: nobody was sent, nobody delivered it, and nobody billed it. The plan says the
client is looked after and the rota never heard about it.

A line counts when the plan is active, its weekday falls inside the window, and no live visit
carries its line inside the window.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta

from rotessa.domain.carers import WEEKDAY_NAMES
from rotessa.errors import InputError
from rotessa.store import parties as client_store
from rotessa.store import plans as plan_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class PlanLineNeverRostered:
    """One agreed visit that never reached the rota."""

    client_reference: str
    plan_version: int
    weekday: str
    start_minute: int
    minutes: int
    task: str
    weeks: int


@dataclass(frozen=True, slots=True)
class PlanLineNeverRosteredReport:
    """Every such line, by client."""

    rows: tuple[PlanLineNeverRostered, ...]

    @property
    def lines(self) -> int:
        return len(self.rows)

    @property
    def minutes(self) -> int:
        return sum(row.minutes * row.weeks for row in self.rows)


def _weeks_with(weekday: int, start: date, end: date) -> int:
    """How many times a weekday falls inside the window."""
    first = start + timedelta(days=(weekday - start.weekday()) % 7)
    if first > end:
        return 0
    return 1 + (end - first).days // 7


def plan_line_never_rostered(
    database: Database, *, start: date, end: date
) -> PlanLineNeverRosteredReport:
    """Which agreed plan lines put nothing on the rota in the window."""
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    rows: list[PlanLineNeverRostered] = []
    for row in plan_store.lines_with_no_visits(database, start=start, end=end):
        weekday = int(str(row["weekday"]))
        weeks = _weeks_with(weekday, start, end)
        if weeks == 0:
            continue
        client = client_store.get_client(database, str(row["client"]))
        rows.append(
            PlanLineNeverRostered(
                client_reference=client.reference,
                plan_version=int(str(row["version"])),
                weekday=WEEKDAY_NAMES[weekday],
                start_minute=int(str(row["start_minute"])),
                minutes=int(str(row["minutes"])),
                task=str(row["task"]),
                weeks=weeks,
            )
        )
    rows.sort(key=lambda row: (row.client_reference, row.weekday, row.start_minute))
    return PlanLineNeverRosteredReport(rows=tuple(rows))
