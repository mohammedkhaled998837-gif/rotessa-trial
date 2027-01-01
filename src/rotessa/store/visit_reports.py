"""The report-shaped queries over the visit table.

The visit store reads and writes one visit; the consistency reports ask the same table which
visits contradict the rest of the record, and there are enough of those to be their own module.
Nothing here writes anything: every function is a question a report asks, kept beside the store
so the SQL lives in one layer rather than in the reports.
"""

from __future__ import annotations

from datetime import date
from sqlite3 import Row

from rotessa.store.database import Database
from rotessa.store.deliveries import CLOSED_VISITS


def duration_disagrees_with_the_window(database: Database, *, start: date, end: date) -> list[Row]:
    """Every live visit in a window too long to fit inside its window.

    A visit carries the window the carer was told and the minutes it is worth. The rota reads the
    window, the pay run and the invoice read the minutes, and a record where the two disagree pays
    for an hour booked as forty-five minutes.
    """
    return database.query_all(
        "SELECT id AS visit_id, client_id AS client, visit_date AS visit_date, "
        "window_start_minute AS start_minute, window_end_minute AS end_minute, "
        "duration_minutes AS minutes "
        "FROM visits WHERE visit_date BETWEEN ? AND ? AND state <> 'cancelled' "
        "AND duration_minutes > window_end_minute - window_start_minute "
        "ORDER BY visit_date, client_id",
        (start.isoformat(), end.isoformat()),
    )


def on_a_pattern_day(database: Database, *, start: date, end: date) -> list[Row]:
    """Every live visit in a window that falls on a weekday its carer never works.

    The pattern is the carer telling the agency which days they cannot work: a school run, a
    second job, a day kept for their own family. A visit assigned on one of those days is a booking
    the carer has already said they cannot do, and it is missed before anybody hears of it.
    """
    rows = database.query_all(
        "SELECT v.id AS visit_id, v.carer_id AS carer, v.client_id AS client, "
        "v.visit_date AS visit_date, v.window_start_minute AS start_minute, "
        "p.weekday AS weekday, p.note AS note "
        "FROM visits v JOIN carer_patterns p ON p.carer_id = v.carer_id "
        "WHERE v.visit_date BETWEEN ? AND ? AND v.state IN ('assigned', 'completed', 'missed') "
        "ORDER BY v.visit_date, v.carer_id",
        (start.isoformat(), end.isoformat()),
    )
    found: list[Row] = []
    for row in rows:
        day = date.fromisoformat(str(row["visit_date"]))
        if day.weekday() == int(str(row["weekday"])):
            found.append(row)
    return found


def after_the_plan_ended(database: Database, *, start: date, end: date) -> list[Row]:
    """Every live visit in a window dated after the client's plan had already ended.

    The plan is the agreement that says what care the client gets and until when. A visit dated
    after it ended is care nobody has agreed to: it goes to a carer, it is delivered, and the funder
    is asked to pay for a plan that closed. A new plan may have been written and the visits never
    moved onto it.
    """
    return database.query_all(
        "SELECT v.id AS visit_id, v.client_id AS client, v.visit_date AS visit_date, "
        "v.duration_minutes AS minutes, cp.ends_on AS plan_ends_on, cp.version AS version "
        "FROM visits v JOIN care_plans cp ON cp.client_id = v.client_id "
        "WHERE v.visit_date BETWEEN ? AND ? AND v.state <> 'cancelled' "
        "AND cp.ends_on IS NOT NULL AND v.visit_date > cp.ends_on "
        "ORDER BY v.visit_date, v.client_id",
        (start.isoformat(), end.isoformat()),
    )


def completed_without_delivered_minutes(database: Database, *, start: date, end: date) -> list[Row]:
    """Every visit in a window marked complete that records no delivered minutes.

    A visit is completed when the carer has been and gone. The delivered minutes are what the pay
    run and the funder's invoice are worked out from, so a completed visit that records none is a
    visit nobody can be paid for and nobody can be billed for, and the carer is short by a call
    they already made.
    """
    return database.query_all(
        CLOSED_VISITS + "SELECT id AS visit_id, carer_id AS carer, client_id AS client, "
        "visit_date AS visit_date, duration_minutes AS minutes "
        "FROM closed_visits WHERE visit_date BETWEEN ?1 AND ?2 AND state = 'completed' "
        "AND (reported_minutes IS NULL OR reported_minutes = 0) "
        "ORDER BY visit_date, client_id",
        (start.isoformat(), end.isoformat()),
    )


def before_the_plan_started(database: Database, *, start: date, end: date) -> list[Row]:
    """Every live visit in a window dated before the client's first plan began.

    The plan is what agrees the care, and its first day is the first day the agency is covered. A
    visit before it is care nobody agreed to: the carer is paid for it, and the funder is asked to
    pay for days their plan had not started.
    """
    return database.query_all(
        "SELECT v.id AS visit_id, v.client_id AS client, c.reference AS client_reference, "
        "v.visit_date AS visit_date, MIN(p.starts_on) AS plan_starts_on, "
        "v.duration_minutes AS minutes "
        "FROM visits v JOIN clients c ON c.id = v.client_id "
        "JOIN care_plans p ON p.client_id = v.client_id "
        "WHERE v.visit_date BETWEEN ? AND ? AND v.state <> 'cancelled' "
        "GROUP BY v.id HAVING v.visit_date < MIN(p.starts_on) "
        "ORDER BY v.visit_date, c.reference",
        (start.isoformat(), end.isoformat()),
    )


def on_carer_unavailability(database: Database, *, start: date, end: date) -> list[Row]:
    """Every live visit in a window booked on a day its carer is marked unavailable.

    Unavailability is the carer telling the agency about days they cannot work that are not part of
    their weekly pattern: a hospital appointment, a funeral, a week away. A visit assigned inside
    one of those blocks is a booking the carer has already said they cannot do.
    """
    return database.query_all(
        "SELECT v.id AS visit_id, v.carer_id AS carer, ca.reference AS carer_reference, "
        "v.client_id AS client, v.visit_date AS visit_date, u.starts_on AS starts_on, "
        "u.ends_on AS ends_on, u.reason AS reason "
        "FROM visits v JOIN carer_unavailability u ON u.carer_id = v.carer_id "
        "JOIN carers ca ON ca.id = v.carer_id "
        "WHERE v.visit_date BETWEEN ? AND ? AND v.state <> 'cancelled' "
        "AND v.carer_id IS NOT NULL AND v.visit_date BETWEEN u.starts_on AND u.ends_on "
        "ORDER BY v.visit_date, ca.reference",
        (start.isoformat(), end.isoformat()),
    )


def completed_before_started(database: Database, *, start: date, end: date) -> list[Row]:
    """Every visit in a window whose completion timestamp comes before its start.

    A visit starts when the carer arrives and is completed when they leave. A record whose
    completion is before its start says the carer left before they arrived, and every length worked
    out from the two is a negative number of minutes.
    """
    return database.query_all(
        "SELECT v.id AS visit_id, c.reference AS client_reference, v.visit_date AS visit_date, "
        "v.started_at AS started_at, v.completed_at AS completed_at "
        "FROM visits v JOIN clients c ON c.id = v.client_id "
        "WHERE v.visit_date BETWEEN ? AND ? AND v.started_at IS NOT NULL "
        "AND v.completed_at IS NOT NULL AND v.completed_at < v.started_at "
        "ORDER BY v.visit_date, c.reference",
        (start.isoformat(), end.isoformat()),
    )


def carer_visits_per_client(database: Database, *, start: date, end: date) -> list[Row]:
    """Delivered visits in a window, one row per client and carer.

    ``first_ever`` is the first day that carer delivered care for that client at all, which is
    what separates a carer the client knows from one who walked in for the first time.
    """
    return database.query_all(
        CLOSED_VISITS
        + "SELECT c.id AS client_id, c.reference AS client_reference, c.name AS client_name, "
        "ca.id AS carer_id, ca.reference AS carer_reference, ca.name AS carer_name, "
        "COUNT(*) AS visits, SUM(v.reported_minutes) AS minutes, "
        "(SELECT MIN(v2.visit_date) FROM visits v2 WHERE v2.client_id = c.id "
        "AND v2.carer_id = ca.id AND v2.minutes_delivered IS NOT NULL) AS first_ever "
        "FROM closed_visits v JOIN clients c ON c.id = v.client_id "
        "JOIN carers ca ON ca.id = v.carer_id "
        "WHERE v.visit_date BETWEEN ?1 AND ?2 AND v.reported_minutes IS NOT NULL "
        "GROUP BY c.id, ca.id "
        "ORDER BY c.reference, visits DESC, ca.reference",
        (start.isoformat(), end.isoformat()),
    )


def visits_after_contract_end(database: Database, *, start: date, end: date) -> list[Row]:
    """Visits in a window for a client whose funder contract had already ended."""
    return database.query_all(
        CLOSED_VISITS
        + "SELECT v.id AS visit_id, c.reference AS client_reference, v.visit_date AS visit_date, "
        "v.state AS state, v.reported_minutes AS minutes_delivered, "
        "f.reference AS funder, n.ends_on AS ends_on "
        "FROM closed_visits v JOIN clients c ON c.id = v.client_id "
        "JOIN funders f ON f.id = c.funder_id "
        "JOIN funder_notices n ON n.funder_id = f.id "
        "WHERE v.visit_date BETWEEN ?1 AND ?2 AND v.visit_date > n.ends_on "
        "AND n.ends_on = (SELECT MAX(n2.ends_on) FROM funder_notices n2 "
        "WHERE n2.funder_id = f.id) "
        "ORDER BY v.visit_date, c.reference",
        (start.isoformat(), end.isoformat()),
    )


def without_notes(database: Database, start: date, end: date) -> list[Row]:
    """Read the completed visit minutes as they stood at the close."""
    return database.query_all(
        CLOSED_VISITS + "SELECT v.id, c.reference AS client_reference, "
        "  ca.reference AS carer_reference, v.visit_date, v.window_start_minute, "
        "  v.window_end_minute, v.reported_minutes AS minutes_delivered "
        "FROM closed_visits v JOIN clients c ON c.id = v.client_id "
        "  LEFT JOIN carers ca ON ca.id = v.carer_id "
        "WHERE v.visit_date BETWEEN ?1 AND ?2 AND v.state = 'completed' "
        "  AND NOT EXISTS (SELECT 1 FROM visit_notes n WHERE n.visit_id = v.id) "
        "ORDER BY v.visit_date, v.window_start_minute",
        (start.isoformat(), end.isoformat()),
    )


def cover_by_client(database: Database, *, start: date, end: date) -> list[Row]:
    return database.query_all(
        "SELECT c.reference AS client_reference, "
        "  count(v.id) AS scheduled, "
        "  sum(CASE WHEN v.carer_id IS NOT NULL THEN 1 ELSE 0 END) AS covered, "
        "  sum(CASE WHEN v.state = 'completed' THEN 1 ELSE 0 END) AS completed, "
        "  sum(CASE WHEN v.state = 'missed' THEN 1 ELSE 0 END) AS missed "
        "FROM visits v JOIN clients c ON c.id = v.client_id "
        "WHERE v.visit_date BETWEEN ? AND ? AND v.state <> 'cancelled' "
        "GROUP BY c.reference ORDER BY c.reference",
        (start.isoformat(), end.isoformat()),
    )


def started_visits(database: Database, *, start: date, end: date) -> list[Row]:
    return database.query_all(
        "SELECT v.id, c.reference AS client_reference, "
        "  ca.reference AS carer_reference, v.visit_date, v.window_start_minute, "
        "  v.window_end_minute, v.started_at "
        "FROM visits v JOIN clients c ON c.id = v.client_id "
        "  LEFT JOIN carers ca ON ca.id = v.carer_id "
        "WHERE v.visit_date BETWEEN ? AND ? AND v.started_at IS NOT NULL "
        "  AND v.state NOT IN ('missed', 'cancelled') "
        "ORDER BY v.visit_date, v.window_start_minute",
        (start.isoformat(), end.isoformat()),
    )
