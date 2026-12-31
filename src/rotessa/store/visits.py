"""Visits: the dated instances that the rota actually works on.

The queries here answer the questions a scheduler asks constantly: what is
this carer already doing that day, how many minutes are they committed for
this week, and which visits are still unassigned. Each is one statement, so
assigning a whole day does not turn into a query per visit.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date, datetime
from sqlite3 import Row

from rotessa.domain.tasks import normalise_task
from rotessa.errors import ConflictError, InputError, NotFoundError, RuleError
from rotessa.specs.enums import VisitState
from rotessa.store.coerce import day, instant, maybe_instant, store_instant, text_or_none
from rotessa.store.database import Database
from rotessa.store.records import Visit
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

_UPDATABLE = frozenset(
    {
        "carer_id",
        "state",
        "window_start_minute",
        "window_end_minute",
        "duration_minutes",
        "started_at",
        "completed_at",
        "minutes_delivered",
        "outcome_note",
        "updated_at",
    }
)

_COLUMNS = (
    "id, client_id, plan_visit_id, carer_id, visit_date, window_start_minute, "
    "window_end_minute, duration_minutes, task, required_skill, state, started_at, "
    "completed_at, minutes_delivered, outcome_note, created_at, updated_at"
)

#: Visit states that still occupy a carer's diary, bound as one parameter.
_OCCUPYING = ("planned", "assigned", "in_progress")


def to_record(row: RowLike) -> Visit:
    return Visit(
        id=str(row["id"]),
        client_id=str(row["client_id"]),
        plan_visit_id=None if row["plan_visit_id"] is None else str(row["plan_visit_id"]),
        carer_id=None if row["carer_id"] is None else str(row["carer_id"]),
        visit_date=day(str(row["visit_date"]), column="visits.visit_date"),
        window_start_minute=int(str(row["window_start_minute"])),
        window_end_minute=int(str(row["window_end_minute"])),
        duration_minutes=int(str(row["duration_minutes"])),
        task=str(row["task"]),
        required_skill=None if row["required_skill"] is None else str(row["required_skill"]),
        state=VisitState.parse(str(row["state"]), field="visit.state"),
        started_at=maybe_instant(
            None if row["started_at"] is None else str(row["started_at"]),
            column="visits.started_at",
        ),
        completed_at=maybe_instant(
            None if row["completed_at"] is None else str(row["completed_at"]),
            column="visits.completed_at",
        ),
        minutes_delivered=(
            None if row["minutes_delivered"] is None else int(str(row["minutes_delivered"]))
        ),
        outcome_note=None if row["outcome_note"] is None else str(row["outcome_note"]),
        created_at=instant(str(row["created_at"]), column="visits.created_at"),
        updated_at=instant(str(row["updated_at"]), column="visits.updated_at"),
    )


def refuse_when_paused(database: Database, *, client_id: str, day_on: date) -> None:
    """Refuse a visit on a day the client's care is suspended.

    A pause is the client's care being suspended: hospital, a holiday, a family stay. Booking a
    visit into one is care nobody wanted, and the rota then reads as covered. Pausing already
    refuses to leave visits inside the pause; this is the same rule from the other side, in the one
    place that writes a visit, so every path that books one inherits it.
    """
    row = database.query_one(
        "SELECT starts_on, ends_on, reason FROM client_pauses WHERE client_id = ? "
        "AND ? BETWEEN starts_on AND ends_on ORDER BY starts_on LIMIT 1",
        (client_id, day_on.isoformat()),
    )
    if row is None:
        return
    raise RuleError(
        "that client's care is paused that day",
        hint="book the visit for a day outside the pause, or end the pause first",
        context={
            "client_id": client_id,
            "visit_date": day_on.isoformat(),
            "pause": f"{row['starts_on']} to {row['ends_on']}",
            "reason": str(row["reason"]),
        },
    )


def insert(database: Database, visit: Visit) -> None:
    refuse_when_paused(database, client_id=visit.client_id, day_on=visit.visit_date)
    insert_row(
        database,
        "visits",
        _COLUMNS,
        (
            visit.id,
            visit.client_id,
            visit.plan_visit_id,
            visit.carer_id,
            visit.visit_date.isoformat(),
            visit.window_start_minute,
            visit.window_end_minute,
            visit.duration_minutes,
            normalise_task(visit.task),
            text_or_none(visit.required_skill),
            str(visit.state),
            store_instant(visit.started_at) if visit.started_at else None,
            store_instant(visit.completed_at) if visit.completed_at else None,
            visit.minutes_delivered,
            text_or_none(visit.outcome_note),
            store_instant(visit.created_at),
            store_instant(visit.updated_at),
        ),
    )


def get(database: Database, visit_id: str) -> Visit:
    row = database.query_one(f"SELECT {_COLUMNS} FROM visits WHERE id = ?", (visit_id,))
    if row is None:
        raise NotFoundError("no such visit", context={"visit_id": visit_id})
    return to_record(row)


def update(
    database: Database,
    visit_id: str,
    changes: Mapping[str, object],
    *,
    expected_updated_at: datetime | None = None,
) -> None:
    """Write a visit's changes, refusing if somebody else wrote to it first.

    Two coordinators working the same morning rota is normal, and the second
    one is working from a row they read before the first one moved it. Passing
    the stamp they read turns that into a refusal instead of a silent overwrite.
    """
    columns = checked_columns(changes, _UPDATABLE)
    values = [changes[column] for column in columns]
    if expected_updated_at is None:
        database.execute(
            f"UPDATE visits SET {assign_clause(columns)} WHERE id = ?", (*values, visit_id)
        )
        return
    cursor = database.execute(
        f"UPDATE visits SET {assign_clause(columns)} WHERE id = ? AND updated_at = ?",
        (*values, visit_id, store_instant(expected_updated_at)),
    )
    if cursor.rowcount == 0:
        raise ConflictError(
            "that visit changed while you were working on it",
            hint="read it again and repeat the change",
            context={"visit_id": visit_id},
        )


def between(
    database: Database,
    *,
    start: date,
    end: date,
    states: Sequence[VisitState] | None = None,
    carer_id: str | None = None,
    client_id: str | None = None,
    limit: int | None = None,
) -> list[Visit]:
    if end < start:
        raise InputError(
            "the range ends before it starts",
            context={"start": start.isoformat(), "end": end.isoformat()},
        )
    clauses = ["visit_date BETWEEN ? AND ?"]
    parameters: list[object] = [start.isoformat(), end.isoformat()]
    if states is not None:
        clauses.append("state IN (SELECT value FROM json_each(?))")
        parameters.append(json_array(str(state) for state in states))
    if carer_id is not None:
        clauses.append("carer_id = ?")
        parameters.append(carer_id)
    if client_id is not None:
        clauses.append("client_id = ?")
        parameters.append(client_id)
    parameters.extend(limit_parameters(limit))
    rows = database.query_all(
        f"SELECT {_COLUMNS} FROM visits WHERE {' AND '.join(clauses)} "
        f"ORDER BY visit_date, window_start_minute{limit_clause(limit)}",
        tuple(parameters),
    )
    return records(rows, to_record)


def carer_day(database: Database, *, carer_id: str, day_on: date) -> list[Visit]:
    """Everything in a carer's diary that day, including what they finished."""
    rows = database.query_all(
        f"SELECT {_COLUMNS} FROM visits WHERE carer_id = ? AND visit_date = ? "
        "AND state IN (SELECT value FROM json_each(?)) "
        "ORDER BY window_start_minute",
        (carer_id, day_on.isoformat(), json_array(_OCCUPYING)),
    )
    return records(rows, to_record)


def carer_minutes_between(database: Database, *, carer_id: str, start: date, end: date) -> int:
    """Minutes a carer is already committed to in a window, from the diary."""
    return database.scalar_int(
        "SELECT coalesce(sum(duration_minutes), 0) FROM visits "
        "WHERE carer_id = ? AND visit_date BETWEEN ? AND ? "
        "AND state IN (SELECT value FROM json_each(?))",
        (carer_id, start.isoformat(), end.isoformat(), json_array(_OCCUPYING)),
    )


def committed_minutes_by_carer(database: Database, *, start: date, end: date) -> dict[str, int]:
    """Minutes committed per carer across a window, in one grouped query."""
    rows = database.query_all(
        "SELECT carer_id, sum(duration_minutes) AS minutes FROM visits "
        "WHERE carer_id IS NOT NULL AND visit_date BETWEEN ? AND ? "
        "AND state IN (SELECT value FROM json_each(?)) GROUP BY carer_id",
        (start.isoformat(), end.isoformat(), json_array(_OCCUPYING)),
    )
    return {str(row["carer_id"]): int(str(row["minutes"])) for row in rows}


def open_between(database: Database, *, client_id: str) -> list[Visit]:
    """Visits for a client that still have to happen or be cancelled."""
    rows = database.query_all(
        f"SELECT {_COLUMNS} FROM visits WHERE client_id = ? "
        "AND state IN ('planned', 'assigned', 'in_progress') ORDER BY visit_date",
        (client_id,),
    )
    return records(rows, to_record)


def unassigned_between(database: Database, *, start: date, end: date) -> list[Visit]:
    rows = database.query_all(
        f"SELECT {_COLUMNS} FROM visits WHERE visit_date BETWEEN ? AND ? "
        "AND state = 'planned' "
        "ORDER BY visit_date, window_start_minute",
        (start.isoformat(), end.isoformat()),
    )
    return records(rows, to_record)


def existing_plan_dates(
    database: Database, *, plan_visit_id: str, start: date, end: date
) -> set[date]:
    """Dates a plan line already has a visit on, so generation stays idempotent."""
    rows = database.query_all(
        "SELECT visit_date FROM visits WHERE plan_visit_id = ? AND visit_date BETWEEN ? AND ?",
        (plan_visit_id, start.isoformat(), end.isoformat()),
    )
    return {date.fromisoformat(str(row["visit_date"])) for row in rows}


def completed_between(database: Database, *, start: date, end: date) -> list[Visit]:
    """Completed visits in a window, which is what billing and pay read."""
    rows = database.query_all(
        f"SELECT {_COLUMNS} FROM visits WHERE visit_date BETWEEN ? AND ? "
        "AND state = 'completed' ORDER BY visit_date, window_start_minute",
        (start.isoformat(), end.isoformat()),
    )
    return records(rows, to_record)


@dataclass(frozen=True, slots=True)
class CareMovement:
    """One delivery or adjustment, retaining the visit date for rate lookup."""

    visit: Visit
    day_on: date
    before: int
    after: int

    @property
    def minutes(self) -> int:
        return self.after - self.before

    def value_at(self, hourly_cents: int) -> int:
        """Reverse the original rounded value before pricing the corrected minutes."""
        return round(self.after * hourly_cents / 60) - round(self.before * hourly_cents / 60)


def care_movements(database: Database, *, start: date, end: date) -> list[CareMovement]:
    """Delivered care for comparisons against billing and pay.

    Before the first bill or run, edits fix the delivery itself. Once a bill
    or run has been withdrawn, its original minutes stay on the visit day.
    Audit order distinguishes edits and withdrawals even on the same day.
    Invoice and pay builders continue to read the current completed visit.
    """
    rows = database.query_all(
        """
        WITH edits AS (
            SELECT a.id, a.entity_id AS visit_id,
                   coalesce(json_extract(a.detail_json, '$.on'), date(a.ts)) AS posted,
                   json_extract(a.detail_json, '$.before') AS prior,
                   json_extract(a.detail_json, '$.after') AS corrected
            FROM audit_log a JOIN visits v ON v.id = a.entity_id
            WHERE a.entity = 'visit' AND a.action = 'visit.correct_minutes'
              AND (EXISTS (
                  SELECT 1 FROM invoice_lines l JOIN invoices i ON i.id = l.invoice_id
                  JOIN clients c ON c.reference = l.client_reference
                  JOIN audit_log w ON w.entity_id = i.id AND w.entity = 'invoice'
                  WHERE c.id = v.client_id AND v.visit_date BETWEEN i.period_start AND i.period_end
                    AND i.issued_on IS NOT NULL AND w.action = 'invoice.void' AND w.id < a.id
              ) OR EXISTS (
                  SELECT 1 FROM pay_lines p JOIN audit_log w
                    ON w.entity_id = p.period_start || '..' || p.period_end
                  WHERE p.carer_id = v.carer_id
                    AND v.visit_date BETWEEN p.period_start AND p.period_end
                    AND p.voided_at IS NOT NULL AND w.entity = 'pay_period'
                    AND w.action = 'pay.void' AND w.id < a.id
              ))
        ), entries AS (
            SELECT v.id AS visit_id, v.visit_date AS posted, 0 AS prior,
                   coalesce((SELECT prior FROM edits WHERE visit_id = v.id ORDER BY id LIMIT 1),
                            v.minutes_delivered, v.duration_minutes) AS corrected
            FROM visits v WHERE v.state = 'completed' AND v.visit_date BETWEEN ?1 AND ?2
            UNION ALL
            SELECT visit_id, posted, prior, corrected FROM edits WHERE posted BETWEEN ?1 AND ?2
        )
        SELECT v.*, e.posted, e.prior, e.corrected
        FROM entries e JOIN visits v ON v.id = e.visit_id
        ORDER BY e.posted, v.window_start_minute, v.id
        """,
        (start.isoformat(), end.isoformat()),
    )
    return [
        CareMovement(
            to_record(row), date.fromisoformat(row["posted"]), row["prior"], row["corrected"]
        )
        for row in rows
    ]


def first_completed_by_client(database: Database) -> dict[str, date]:
    """The day of each client's earliest completed visit, whenever it was."""
    rows = database.query_all(
        "SELECT client_id, min(visit_date) AS first_on FROM visits "
        "WHERE state = 'completed' GROUP BY client_id",
        (),
    )
    return {
        str(row["client_id"]): day(str(row["first_on"]), column="visits.visit_date") for row in rows
    }


def last_completed_by_client(database: Database, *, as_of: date) -> dict[str, date]:
    """The day of each client's most recent completed visit, up to and including a day.

    A client with no row here has not been visited at all, which is a different answer
    from a client whose last visit was long ago and has to stay one.
    """
    rows = database.query_all(
        "SELECT client_id, max(visit_date) AS last_on FROM visits "
        "WHERE state = 'completed' AND visit_date <= ? GROUP BY client_id",
        (as_of.isoformat(),),
    )
    return {
        str(row["client_id"]): day(str(row["last_on"]), column="visits.visit_date") for row in rows
    }


def count_by_state(database: Database, *, start: date, end: date) -> dict[str, int]:
    rows = database.query_all(
        "SELECT state, count(*) AS total FROM visits WHERE visit_date BETWEEN ? AND ? "
        "GROUP BY state",
        (start.isoformat(), end.isoformat()),
    )
    return {str(row["state"]): int(str(row["total"])) for row in rows}


def assigned_to_between(
    database: Database, *, carer_id: str, start: date, end: date
) -> list[Visit]:
    """Visits already assigned to a carer in a window, soonest first."""
    rows = database.query_all(
        f"SELECT {_COLUMNS} FROM visits WHERE carer_id = ? AND visit_date BETWEEN ? AND ? "
        "AND state IN ('planned', 'assigned') "
        "ORDER BY visit_date, window_start_minute",
        (carer_id, start.isoformat(), end.isoformat()),
    )
    return records(rows, to_record)


def release(database: Database, visit_id: str, *, updated_at: str) -> None:
    """Take a visit back to unassigned, freeing the carer's diary."""
    database.execute(
        "UPDATE visits SET carer_id = NULL, state = 'planned', updated_at = ? WHERE id = ?",
        (updated_at, visit_id),
    )


def cancelled_between(database: Database, *, start: date, end: date) -> list[Visit]:
    """Visits cancelled in a window, by the day they were meant to happen.

    A cancelled visit is not a missed one: somebody decided in advance that the care
    would not be delivered, and the reason is recorded against it.
    """
    rows = database.query_all(
        f"SELECT {_COLUMNS} FROM visits WHERE visit_date BETWEEN ? AND ? "
        "AND state = 'cancelled' ORDER BY visit_date, window_start_minute",
        (start.isoformat(), end.isoformat()),
    )
    return records(rows, to_record)


def count_by_weekday(database: Database, *, start: date, end: date) -> list[tuple[int, str, int]]:
    """How many visits fell on each weekday, and in what state, as (weekday, state, count).

    ``strftime`` counts Sunday as zero, which is not how the rest of the code names a
    weekday, so the caller reads the number as Python does and not as SQLite does.
    """
    rows = database.query_all(
        "SELECT ((cast(strftime('%w', visit_date) AS integer) + 6) % 7) AS weekday, "
        "       state AS state, count(*) AS visits "
        "FROM visits WHERE visit_date BETWEEN ? AND ? "
        "GROUP BY weekday, state ORDER BY weekday",
        (start.isoformat(), end.isoformat()),
    )
    return [(int(str(row["weekday"])), str(row["state"]), int(str(row["visits"]))) for row in rows]


def repeated_visits(database: Database, *, start: date, end: date) -> list[Row]:
    """Every client-day-window that more than one live visit claims.

    Two visits for the same client at the same time on the same day is care that was put on the
    rota twice: a plan generated it and somebody added it by hand, or the generator ran twice. Both
    of them go to a carer and both of them are billed.
    """
    return database.query_all(
        "SELECT v.client_id AS client, v.visit_date AS visit_date, "
        "v.window_start_minute AS start_minute, v.window_end_minute AS end_minute, "
        "count(*) AS visits, group_concat(v.id, ' ') AS ids, sum(v.duration_minutes) AS minutes "
        "FROM visits v WHERE v.visit_date BETWEEN ? AND ? AND v.state <> 'cancelled' "
        "GROUP BY v.client_id, v.visit_date, v.window_start_minute, v.window_end_minute "
        "HAVING count(*) > 1 ORDER BY v.visit_date, v.client_id",
        (start.isoformat(), end.isoformat()),
    )


def unplanned_for_planned_clients(database: Database, *, start: date, end: date) -> list[Row]:
    """Every live visit in a window whose client has an active plan but no plan line behind it.

    A client with an active plan has agreed visits. A visit that carries no plan line is care
    somebody added by hand: sometimes right, often a workaround that never went back into the plan,
    and it is invisible to every report that prices the plan.
    """
    return database.query_all(
        "SELECT v.id AS visit_id, v.client_id AS client, v.visit_date AS visit_date, "
        "v.duration_minutes AS minutes, v.task AS task, v.state AS state "
        "FROM visits v WHERE v.visit_date BETWEEN ? AND ? AND v.state <> 'cancelled' "
        "AND v.plan_visit_id IS NULL AND EXISTS ("
        "SELECT 1 FROM care_plans cp WHERE cp.client_id = v.client_id AND cp.state = 'active') "
        "ORDER BY v.visit_date, v.client_id",
        (start.isoformat(), end.isoformat()),
    )


def on_client_pauses(database: Database, *, start: date, end: date) -> list[Row]:
    """Every live visit in a window that falls inside a pause on that client's care.

    A pause is the client's care being suspended: hospital, a holiday, a family stay. A visit that
    falls inside one is care nobody wanted on that day. It still goes to a carer, and it is still
    billed unless somebody catches it.
    """
    return database.query_all(
        "SELECT v.id AS visit_id, v.client_id AS client, v.visit_date AS visit_date, "
        "v.duration_minutes AS minutes, p.starts_on AS pause_start, p.ends_on AS pause_end, "
        "p.reason AS reason "
        "FROM visits v JOIN client_pauses p ON p.client_id = v.client_id "
        "WHERE v.visit_date BETWEEN ? AND ? AND v.state <> 'cancelled' "
        "AND v.visit_date BETWEEN p.starts_on AND p.ends_on "
        "ORDER BY v.visit_date, v.client_id",
        (start.isoformat(), end.isoformat()),
    )


def moved_from_the_plan_line(database: Database, *, start: date, end: date) -> list[Row]:
    """Every live visit in a window whose time or length no longer matches its plan line.

    A visit generated from a plan line carries that line's window and length. When the rota moves
    the visit, the plan still says the original: the client is told one time, the carer is sent at
    another, and the invoice is described by the plan. The move is often right and the plan stale.
    """
    return database.query_all(
        "SELECT v.id AS visit_id, v.client_id AS client, v.visit_date AS visit_date, "
        "v.window_start_minute AS start_minute, v.window_end_minute AS end_minute, "
        "v.duration_minutes AS minutes, pv.window_start_minute AS planned_start, "
        "pv.window_end_minute AS planned_end, pv.duration_minutes AS planned_minutes "
        "FROM visits v JOIN plan_visits pv ON pv.id = v.plan_visit_id "
        "WHERE v.visit_date BETWEEN ? AND ? AND v.state <> 'cancelled' "
        "AND (v.window_start_minute <> pv.window_start_minute "
        "OR v.window_end_minute <> pv.window_end_minute "
        "OR v.duration_minutes <> pv.duration_minutes) "
        "ORDER BY v.visit_date, v.client_id",
        (start.isoformat(), end.isoformat()),
    )
