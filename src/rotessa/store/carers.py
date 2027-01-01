"""Carers, the skills they hold, and the days they cannot work."""

from __future__ import annotations

from collections.abc import Mapping
from datetime import date

from rotessa.errors import InputError, NotFoundError
from rotessa.specs.enums import CarerStatus, EmploymentType
from rotessa.store import stranded as stranded_store
from rotessa.store.coerce import instant, store_instant
from rotessa.store.database import Database
from rotessa.store.records import Carer, CarerPattern
from rotessa.store.rows import RowLike
from rotessa.store.sql import (
    assign_clause,
    checked_columns,
    insert_row,
    json_array,
    limit_clause,
    limit_parameters,
    records,
)

_UPDATABLE = frozenset({"contracted_minutes_per_week", "status", "employment_type", "updated_at"})

_COLUMNS = (
    "id, reference, name, employment_type, contracted_minutes_per_week, pay_rate_cents, status, "
    "created_at, updated_at"
)


def to_record(row: RowLike) -> Carer:
    return Carer(
        id=str(row["id"]),
        reference=str(row["reference"]),
        name=str(row["name"]),
        employment_type=EmploymentType.parse(
            str(row["employment_type"]), field="carer.employment_type"
        ),
        contracted_minutes_per_week=int(str(row["contracted_minutes_per_week"])),
        pay_rate_cents=int(str(row["pay_rate_cents"])),
        status=CarerStatus.parse(str(row["status"]), field="carer.status"),
        created_at=instant(str(row["created_at"]), column="carers.created_at"),
        updated_at=instant(str(row["updated_at"]), column="carers.updated_at"),
    )


def insert(database: Database, carer: Carer) -> None:
    insert_row(
        database,
        "carers",
        _COLUMNS,
        (
            carer.id,
            carer.reference,
            carer.name,
            str(carer.employment_type),
            carer.contracted_minutes_per_week,
            carer.pay_rate_cents,
            str(carer.status),
            store_instant(carer.created_at),
            store_instant(carer.updated_at),
        ),
    )


def get(database: Database, carer_id: str) -> Carer:
    row = database.query_one(f"SELECT {_COLUMNS} FROM carers WHERE id = ?", (carer_id,))
    if row is None:
        raise NotFoundError("no such carer", context={"carer_id": carer_id})
    return to_record(row)


def find(database: Database, reference: str) -> Carer | None:
    row = database.query_one(
        f"SELECT {_COLUMNS} FROM carers WHERE reference = ?", (reference.strip().upper(),)
    )
    return None if row is None else to_record(row)


def list_carers(
    database: Database, *, status: CarerStatus | None = None, limit: int | None = None
) -> list[Carer]:
    if limit is not None and limit < 1:
        raise InputError("limit must be at least 1", context={"limit": str(limit)})
    if status is None:
        rows = database.query_all(
            f"SELECT {_COLUMNS} FROM carers ORDER BY reference{limit_clause(limit)}",
            limit_parameters(limit),
        )
    else:
        rows = database.query_all(
            f"SELECT {_COLUMNS} FROM carers WHERE status = ? ORDER BY reference"
            f"{limit_clause(limit)}",
            (str(status), *limit_parameters(limit)),
        )
    return records(rows, to_record)


def update(database: Database, carer_id: str, changes: Mapping[str, object]) -> None:
    columns = checked_columns(changes, _UPDATABLE)
    values = [changes[column] for column in columns]
    database.execute(
        f"UPDATE carers SET {assign_clause(columns)} WHERE id = ?", (*values, carer_id)
    )


def add_skill(database: Database, carer_id: str, skill: str) -> None:
    cleaned = skill.strip().lower()
    if not cleaned:
        raise InputError("a skill needs a name", context={"field": "skill"})
    database.execute(
        "INSERT INTO carer_skills (carer_id, skill) VALUES (?, ?) "
        "ON CONFLICT(carer_id, skill) DO NOTHING",
        (carer_id, cleaned),
    )


def skills_for(database: Database, carer_id: str) -> list[str]:
    rows = database.query_all(
        "SELECT skill FROM carer_skills WHERE carer_id = ? ORDER BY skill", (carer_id,)
    )
    return [str(row["skill"]) for row in rows]


def carers_with_skill(database: Database, skill: str, *, exact: bool = False) -> list[str]:
    """Every carer id holding a skill, in one query."""
    rows = database.query_all(
        "SELECT carer_id FROM carer_skills WHERE skill = ?",
        (skill if exact else skill.strip().lower(),),
    )
    return [str(row["carer_id"]) for row in rows]


def add_unavailability(
    database: Database,
    *,
    entry_id: str,
    carer_id: str,
    starts_on: date,
    ends_on: date,
    reason: str,
    release: bool = False,
    updated_at: str = "",
    message: str = "that carer already has {count} visit(s) in the period",
    hint: str = "release the visits back to the unassigned pool, or pick other days",
) -> tuple[str, ...]:
    """Record a stretch the carer cannot work, refusing one that strands visits.

    A visit already in that stretch is care nobody will deliver, and the rota still reads as
    covered, so it is refused unless the caller asks for the visits to be taken back off the diary.
    The refusal lives here rather than in the command so every path that books leave inherits it.
    """
    if ends_on < starts_on:
        raise InputError(
            "unavailability ends before it starts",
            context={"starts_on": starts_on.isoformat(), "ends_on": ends_on.isoformat()},
        )
    if not reason.strip():
        raise InputError("unavailability needs a reason", context={"field": "reason"})
    released = stranded_store.guard(
        database,
        start=starts_on,
        end=ends_on,
        carer_id=carer_id,
        release=release,
        updated_at=updated_at,
        message=message,
        hint=hint,
        context={"carer_id": carer_id, "from": starts_on.isoformat(), "to": ends_on.isoformat()},
    )
    database.execute(
        "INSERT INTO carer_unavailability (id, carer_id, starts_on, ends_on, reason) "
        "VALUES (?, ?, ?, ?, ?)",
        (entry_id, carer_id, starts_on.isoformat(), ends_on.isoformat(), reason.strip()),
    )
    return released


def unavailable_between(
    database: Database, *, start: date, end: date, carer_ids: list[str] | None = None
) -> dict[str, list[tuple[date, date, str]]]:
    """Unavailability overlapping a window, grouped by carer.

    One query for every carer, because the rota asks this question about all
    of them at once.
    """
    parameters: list[object] = [end.isoformat(), start.isoformat()]
    filter_clause = ""
    if carer_ids is not None:
        filter_clause = " AND carer_id IN (SELECT value FROM json_each(?))"
        parameters.append(json_array(carer_ids))
    rows = database.query_all(
        "SELECT carer_id, starts_on, ends_on, reason FROM carer_unavailability "
        "WHERE starts_on <= ? AND ends_on >= ?" + filter_clause,
        tuple(parameters),
    )
    grouped: dict[str, list[tuple[date, date, str]]] = {}
    for row in rows:
        grouped.setdefault(str(row["carer_id"]), []).append(
            (
                date.fromisoformat(str(row["starts_on"])),
                date.fromisoformat(str(row["ends_on"])),
                str(row["reason"]),
            )
        )
    return grouped


def add_pattern(
    database: Database,
    pattern: CarerPattern,
    *,
    from_day: date,
    horizon_days: int,
    release: bool = False,
    updated_at: str = "",
    message: str = "that carer already has {count} visit(s) on that weekday",
    hint: str = "release those visits back to the unassigned pool, or pick another weekday",
) -> tuple[str, ...]:
    """Record a weekday this carer never works, refusing one that strands visits.

    The pattern repeats until it is removed, so it is checked against every visit already in that
    weekday inside the horizon the rota is written. The refusal lives here so any path that records
    a pattern inherits it, the way booking leave already refuses.
    """
    released = stranded_store.guard(
        database,
        start=from_day,
        end=date.fromordinal(from_day.toordinal() + horizon_days),
        carer_id=pattern.carer_id,
        weekdays=frozenset({pattern.weekday}),
        release=release,
        updated_at=updated_at,
        message=message,
        hint=hint,
        context={"carer_id": pattern.carer_id, "weekday": pattern.weekday},
    )
    insert_row(
        database,
        "carer_patterns",
        "id, carer_id, weekday, note, created_at, created_by",
        (
            pattern.id,
            pattern.carer_id,
            pattern.weekday,
            pattern.note,
            store_instant(pattern.created_at),
            pattern.created_by,
        ),
    )
    return released


def patterns_for(database: Database, carer_id: str) -> list[tuple[int, str]]:
    """The weekdays this carer never works, with the note beside each one."""
    rows = database.query_all(
        "SELECT weekday, note FROM carer_patterns WHERE carer_id = ? ORDER BY weekday",
        (carer_id,),
    )
    return [(int(row["weekday"]), str(row["note"])) for row in rows]


def skill_counts(database: Database) -> dict[str, int]:
    """How many active carers hold each skill, which is what a rota can be built from.

    An inactive carer's skills are not capacity: they are not on the rota, so a skill
    held only by them is a skill the agency cannot currently deliver.
    """
    rows = database.query_all(
        "SELECT cs.skill AS skill, count(*) AS carers "
        "FROM carer_skills cs JOIN carers c ON c.id = cs.carer_id "
        "WHERE c.status = ? GROUP BY cs.skill ORDER BY skill",
        (str(CarerStatus.ACTIVE),),
    )
    return {str(row["skill"]): int(str(row["carers"])) for row in rows}


def pattern_notes(database: Database, weekday: int) -> dict[str, str]:
    """Carers who never work this weekday and their notes, including empty notes."""
    rows = database.query_all(
        "SELECT carer_id, note FROM carer_patterns WHERE weekday = ?", (weekday,)
    )
    return {str(row["carer_id"]): str(row["note"]) for row in rows}
