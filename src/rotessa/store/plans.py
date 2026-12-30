"""Reading and writing care plans and their weekly visit lines."""

from __future__ import annotations

from datetime import date
from sqlite3 import Row

from rotessa.domain.tasks import normalise_task
from rotessa.errors import NotFoundError
from rotessa.specs.enums import PlanState
from rotessa.store import coerce
from rotessa.store.database import Database
from rotessa.store.records import CarePlan, PlanVisit
from rotessa.store.rows import RowLike
from rotessa.store.sql import insert_row

_PLAN_COLUMNS = (
    "id, client_id, version, state, starts_on, ends_on, review_due_on, created_at, created_by"
)

_PLAN_VISIT_COLUMNS = (
    "id, care_plan_id, weekday, window_start_minute, window_end_minute, duration_minutes, "
    "required_skill, task"
)


def insert_plan(database: Database, plan: CarePlan) -> None:
    insert_row(
        database,
        "care_plans",
        _PLAN_COLUMNS,
        (
            plan.id,
            plan.client_id,
            plan.version,
            str(plan.state),
            plan.starts_on.isoformat(),
            coerce.store_day(plan.ends_on),
            coerce.store_day(plan.review_due_on),
            coerce.store_instant(plan.created_at),
            plan.created_by,
        ),
    )


def plan_to_record(row: RowLike) -> CarePlan:
    return CarePlan(
        id=str(row["id"]),
        client_id=str(row["client_id"]),
        version=int(str(row["version"])),
        state=PlanState.parse(str(row["state"]), field="plan.state"),
        starts_on=coerce.day(str(row["starts_on"]), column="care_plans.starts_on"),
        ends_on=coerce.maybe_day(coerce.opt_str(row, "ends_on"), column="care_plans.ends_on"),
        review_due_on=coerce.maybe_day(
            coerce.opt_str(row, "review_due_on"),
            column="care_plans.review_due_on",
        ),
        created_at=coerce.instant(str(row["created_at"]), column="care_plans.created_at"),
        created_by=str(row["created_by"]),
    )


def get_plan(database: Database, plan_id: str) -> CarePlan:
    row = database.query_one(f"SELECT {_PLAN_COLUMNS} FROM care_plans WHERE id = ?", (plan_id,))
    if row is None:
        raise NotFoundError("no such care plan", context={"plan_id": plan_id})
    return plan_to_record(row)


def active_plan_for(database: Database, client_id: str) -> CarePlan | None:
    row = database.query_one(
        f"SELECT {_PLAN_COLUMNS} FROM care_plans WHERE client_id = ? AND state = 'active' "
        "ORDER BY version DESC LIMIT 1",
        (client_id,),
    )
    return None if row is None else plan_to_record(row)


def plan_in_force(database: Database, client_id: str, *, on: date) -> CarePlan | None:
    """The plan version that covers a day: the newest one that started on or before it.

    A review rolls the plan into a new version that starts on the review day, so the newest
    version is the one for today and not the one for last month. Reading the newest version for
    a date before it started is how a rota for March came back empty after a review booked for
    June.
    """
    row = database.query_one(
        f"SELECT {_PLAN_COLUMNS} FROM care_plans WHERE client_id = ? AND starts_on <= ? "
        "AND state != 'ended' ORDER BY version DESC LIMIT 1",
        (client_id, coerce.store_day(on)),
    )
    return None if row is None else plan_to_record(row)


def plans_for(database: Database, client_id: str) -> list[CarePlan]:
    rows = database.query_all(
        f"SELECT {_PLAN_COLUMNS} FROM care_plans WHERE client_id = ? ORDER BY version",
        (client_id,),
    )
    return [plan_to_record(row) for row in rows]


def set_plan_state(database: Database, plan_id: str, state: PlanState) -> None:
    database.execute("UPDATE care_plans SET state = ? WHERE id = ?", (str(state), plan_id))


def insert_plan_visit(database: Database, visit: PlanVisit) -> None:
    insert_row(
        database,
        "plan_visits",
        _PLAN_VISIT_COLUMNS,
        (
            visit.id,
            visit.care_plan_id,
            visit.weekday,
            visit.window_start_minute,
            visit.window_end_minute,
            visit.duration_minutes,
            coerce.text_or_none(visit.required_skill),
            normalise_task(visit.task),
        ),
    )


def plan_visit_to_record(row: RowLike) -> PlanVisit:
    return PlanVisit(
        id=str(row["id"]),
        care_plan_id=str(row["care_plan_id"]),
        weekday=int(str(row["weekday"])),
        window_start_minute=int(str(row["window_start_minute"])),
        window_end_minute=int(str(row["window_end_minute"])),
        duration_minutes=int(str(row["duration_minutes"])),
        required_skill=coerce.opt_str(row, "required_skill"),
        task=str(row["task"]),
    )


def plan_visits_for(database: Database, plan_id: str) -> list[PlanVisit]:
    rows = database.query_all(
        f"SELECT {_PLAN_VISIT_COLUMNS} FROM plan_visits WHERE care_plan_id = ? "
        "ORDER BY weekday, window_start_minute",
        (plan_id,),
    )
    return [plan_visit_to_record(row) for row in rows]


def planned_minutes_per_week(database: Database, plan_id: str) -> int:
    return database.scalar_int(
        "SELECT coalesce(sum(duration_minutes), 0) FROM plan_visits WHERE care_plan_id = ?",
        (plan_id,),
    )


def active_planned_minutes_by_client(database: Database) -> dict[str, int]:
    """The minutes a week each client's active plan asks for, in one grouped query.

    Only the active version counts: a superseded plan is what the care used to be, and adding
    it to the current one would say the agency plans care it has stopped planning.
    """
    rows = database.query_all(
        "SELECT cp.client_id AS client, coalesce(sum(pv.duration_minutes), 0) AS minutes "
        "FROM care_plans cp JOIN plan_visits pv ON pv.care_plan_id = cp.id "
        "WHERE cp.state = ? GROUP BY cp.client_id",
        (str(PlanState.ACTIVE),),
    )
    return {str(row["client"]): int(str(row["minutes"])) for row in rows}


def active_plan_lines(database: Database) -> list[tuple[str, str, int]]:
    """Every line of every active plan, as (client, task, minutes a week).

    Only the active version counts: a superseded plan is what the care used to be, and pricing it
    would say the agency has agreed to care it no longer plans.
    """
    rows = database.query_all(
        "SELECT cp.client_id AS client, pv.task AS task, sum(pv.duration_minutes) AS minutes "
        "FROM care_plans cp JOIN plan_visits pv ON pv.care_plan_id = cp.id "
        "WHERE cp.state = ? GROUP BY cp.client_id, pv.task ORDER BY cp.client_id, pv.task",
        (str(PlanState.ACTIVE),),
    )
    return [(str(row["client"]), str(row["task"]), int(str(row["minutes"]))) for row in rows]


def plans_due_for_review(database: Database, *, as_of: date) -> list[CarePlan]:
    rows = database.query_all(
        f"SELECT {_PLAN_COLUMNS} FROM care_plans WHERE state = 'active' "
        "AND review_due_on IS NOT NULL AND review_due_on <= ? ORDER BY review_due_on",
        (as_of.isoformat(),),
    )
    return [plan_to_record(row) for row in rows]


def plan_spans(database: Database) -> list[tuple[str, date, date | None]]:
    """Each client's care as one span: when it first started and, if it is over, when it ended.

    A client has a version history of plans rather than one row, so a report about who
    is on the books needs the span those versions make together. The end is only known
    when no version is still open: an open plan means the care has not ended, whatever
    an older version said about it.
    """
    rows = database.query_all(
        "SELECT client_id, "
        "       MIN(starts_on) AS starts_on, "
        "       CASE WHEN SUM(CASE WHEN ends_on IS NULL THEN 1 ELSE 0 END) > 0 "
        "            THEN NULL ELSE MAX(ends_on) END AS ends_on "
        "FROM care_plans GROUP BY client_id ORDER BY client_id",
        (),
    )
    return [
        (
            str(row["client_id"]),
            coerce.day(str(row["starts_on"]), column="care_plans.starts_on"),
            None
            if row["ends_on"] is None
            else coerce.day(str(row["ends_on"]), column="care_plans.ends_on"),
        )
        for row in rows
    ]


def ending_between(database: Database, *, start: date, end: date) -> list[CarePlan]:
    """Every plan version whose care ends in a window, by the day it ends.

    A version that ends is a version of the plan rather than the client leaving, so a client
    whose care is rewritten can appear twice; the version and the day say which is which.
    """
    rows = database.query_all(
        f"SELECT {_PLAN_COLUMNS} FROM care_plans WHERE ends_on BETWEEN ? AND ? "
        "ORDER BY ends_on, client_id",
        (start.isoformat(), end.isoformat()),
    )
    return [plan_to_record(row) for row in rows]


def plans_starting_between(database: Database, *, start: date, end: date) -> list[CarePlan]:
    """Every plan version whose care starts in a window, by the day it starts.

    A plan is a version of a client's care, so a window that holds two of them for one
    client is a plan that was rewritten rather than a client who arrived twice.
    """
    rows = database.query_all(
        f"SELECT {_PLAN_COLUMNS} FROM care_plans WHERE starts_on BETWEEN ? AND ? "
        "ORDER BY starts_on, client_id",
        (start.isoformat(), end.isoformat()),
    )
    return [plan_to_record(row) for row in rows]


def required_skills(database: Database) -> list[tuple[str, int]]:
    """Every skill an active plan line asks for, with the number of lines asking for it.

    A skill is required while the plan that names it is the active one: a superseded
    version is history, and counting it would say the agency needs care it no longer
    plans to deliver.
    """
    rows = database.query_all(
        "SELECT pv.required_skill AS skill, count(*) AS lines "
        "FROM plan_visits pv JOIN care_plans cp ON cp.id = pv.care_plan_id "
        "WHERE cp.state = ? AND pv.required_skill IS NOT NULL "
        "  AND length(trim(pv.required_skill)) > 0 "
        "GROUP BY pv.required_skill ORDER BY lines DESC, skill",
        (str(PlanState.ACTIVE),),
    )
    return [(str(row["skill"]).strip(), int(str(row["lines"]))) for row in rows]


def visits_without_a_task(database: Database) -> list[Row]:
    """Every line of an active plan that says nothing about what the visit is for.

    A plan line carries the task, and the task is what the rota hands the carer. A line with no
    task is a visit somebody is sent to without being told what to do.
    """
    return database.query_all(
        "SELECT cp.client_id AS client, cp.version AS version, pv.weekday AS weekday, "
        "pv.window_start_minute AS start_minute, pv.duration_minutes AS minutes "
        "FROM care_plans cp JOIN plan_visits pv ON pv.care_plan_id = cp.id "
        "WHERE cp.state = ? AND trim(pv.task) = '' "
        "ORDER BY cp.client_id, pv.weekday, pv.window_start_minute",
        (str(PlanState.ACTIVE),),
    )


def lines_with_no_visits(database: Database, *, start: date, end: date) -> list[Row]:
    """Every line of an active plan that put no visit on the rota in the window.

    A plan line is the agreement that a visit happens on that weekday. If no visit was ever
    generated from it inside a window that contains the weekday, the care was agreed and never
    rostered: nobody was sent, and nobody was billed.
    """
    return database.query_all(
        "SELECT cp.client_id AS client, cp.version AS version, pv.id AS line, "
        "pv.weekday AS weekday, pv.window_start_minute AS start_minute, "
        "pv.duration_minutes AS minutes, pv.task AS task "
        "FROM care_plans cp JOIN plan_visits pv ON pv.care_plan_id = cp.id "
        "WHERE cp.state = ? AND NOT EXISTS ("
        "SELECT 1 FROM visits v WHERE v.plan_visit_id = pv.id "
        "AND v.visit_date BETWEEN ? AND ? AND v.state <> 'cancelled') "
        "ORDER BY cp.client_id, pv.weekday, pv.window_start_minute",
        (str(PlanState.ACTIVE), start.isoformat(), end.isoformat()),
    )


def review_before_it_starts(database: Database) -> list[Row]:
    """Every plan whose first review falls due before the plan itself starts.

    A review is a look at care that has been running. One due before the plan starts asks the
    office to review care nobody has received yet: the review pack lists it, the client is rung
    about a plan that has not begun, and the real review date is not on the record at all.
    """
    return database.query_all(
        "SELECT cp.id AS plan_id, cp.client_id AS client, cp.version AS version, "
        "cp.starts_on AS starts_on, cp.review_due_on AS review_due_on "
        "FROM care_plans cp WHERE cp.review_due_on IS NOT NULL AND cp.review_due_on < cp.starts_on "
        "ORDER BY cp.starts_on, cp.client_id",
    )


def ending_before_starting(database: Database, *, start: date, end: date) -> list[Row]:
    """Every plan starting in a window whose last day comes before its first.

    A plan says which days it covers, and every visit is priced against it. A plan whose end is
    before its start covers no days at all: the rota cannot put a visit inside it, and the funder is
    told care was agreed for a stretch that runs backwards.
    """
    return database.query_all(
        "SELECT p.id AS plan_id, p.client_id AS client, c.reference AS client_reference, "
        "p.version AS version, p.starts_on AS starts_on, p.ends_on AS ends_on "
        "FROM care_plans p JOIN clients c ON c.id = p.client_id "
        "WHERE p.starts_on BETWEEN ? AND ? AND p.ends_on IS NOT NULL AND p.ends_on < p.starts_on "
        "ORDER BY p.starts_on, c.reference",
        (coerce.store_day(start), coerce.store_day(end)),
    )


def review_due_after_the_end(database: Database, *, start: date, end: date) -> list[Row]:
    """Every plan starting in a window whose review falls due after the plan has ended.

    The review is the conversation that decides whether the care carries on. A review due after the
    plan's last day is a review nobody will hold: the plan has already run out, so the review is
    never chased, and the client's care ends without the conversation that should have renewed it.
    """
    return database.query_all(
        "SELECT p.id AS plan_id, p.client_id AS client, c.reference AS client_reference, "
        "p.version AS version, p.ends_on AS ends_on, p.review_due_on AS review_due_on "
        "FROM care_plans p JOIN clients c ON c.id = p.client_id "
        "WHERE p.starts_on BETWEEN ? AND ? AND p.ends_on IS NOT NULL "
        "AND p.review_due_on IS NOT NULL AND p.review_due_on > p.ends_on "
        "ORDER BY p.review_due_on, c.reference",
        (coerce.store_day(start), coerce.store_day(end)),
    )
