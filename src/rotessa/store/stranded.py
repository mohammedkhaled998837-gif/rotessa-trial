"""The visits a change of schedule would strand, and taking them back off the diary.

Leave, a weekly pattern and a pause all say the same thing: that time is not available any more. A
visit already written into it is care nobody will deliver, and it still reads as covered in the
rota, which is worse than an empty slot because nobody goes looking for it.

The rule is one rule, so it is written once here, beside the query that finds the visits. Every
writer that changes a schedule calls it, so a caller cannot forget it and a new caller inherits it.
"""

from __future__ import annotations

from datetime import date

from rotessa.errors import RuleError
from rotessa.store import visits as visit_store
from rotessa.store.database import Database


def stranded(
    database: Database,
    *,
    start: date,
    end: date,
    carer_id: str | None = None,
    client_id: str | None = None,
    weekdays: frozenset[int] | None = None,
) -> list[str]:
    """The visits in a window that a schedule change would leave nobody delivering.

    A visit counts while it is still going to happen: a completed, missed or cancelled one is a
    record of what happened, not a promise about what will. ``weekdays`` narrows it to the days a
    repeating change affects, counted from Monday as the rest of the file counts them.
    """
    if end < start:
        return []
    clauses = ["visit_date BETWEEN ? AND ?", "state IN ('planned', 'assigned')"]
    parameters: list[object] = [start.isoformat(), end.isoformat()]
    if carer_id is not None:
        clauses.append("carer_id = ?")
        parameters.append(carer_id)
    if client_id is not None:
        clauses.append("client_id = ?")
        parameters.append(client_id)
    rows = database.query_all(
        f"SELECT id, visit_date FROM visits WHERE {' AND '.join(clauses)} "
        "ORDER BY visit_date, window_start_minute",
        tuple(parameters),
    )
    found: list[str] = []
    for row in rows:
        day = date.fromisoformat(str(row["visit_date"]))
        if weekdays is not None and day.weekday() not in weekdays:
            continue
        found.append(str(row["id"]))
    return found


def guard(
    database: Database,
    *,
    start: date,
    end: date,
    message: str,
    hint: str,
    context: dict[str, object],
    release: bool,
    updated_at: str,
    carer_id: str | None = None,
    client_id: str | None = None,
    weekdays: frozenset[int] | None = None,
) -> tuple[str, ...]:
    """Refuse a schedule change that strands visits, or take them back off the diary.

    The wording belongs to the caller, because a pattern and a pause are refused for different
    reasons to different people, and it may say how many visits it found with ``{count}``. The
    finding and the releasing do not, so they are here.
    """
    found = stranded(
        database,
        start=start,
        end=end,
        carer_id=carer_id,
        client_id=client_id,
        weekdays=weekdays,
    )
    if found and not release:
        raise RuleError(message.format(count=len(found)), hint=hint, context=context)
    for visit_id in found:
        visit_store.release(database, visit_id, updated_at=updated_at)
    return tuple(found)
