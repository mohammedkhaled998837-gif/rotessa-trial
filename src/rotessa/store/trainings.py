"""Reading and writing the training record."""

from __future__ import annotations

from datetime import date
from sqlite3 import Row

from rotessa.specs.enums import TrainingCourse
from rotessa.store.coerce import day, instant, store_day, store_instant
from rotessa.store.database import Database
from rotessa.store.records import Training
from rotessa.store.rows import RowLike
from rotessa.store.sql import insert_row, owned_rows, rows_between

_COLUMNS = (
    "id, carer_id, course, completed_on, expires_on, provider, reference, created_at, created_by"
)


def to_record(row: RowLike) -> Training:
    return Training(
        id=str(row["id"]),
        carer_id=str(row["carer_id"]),
        course=TrainingCourse.parse(str(row["course"]), field="training.course"),
        completed_on=day(row["completed_on"], column="completed_on"),
        expires_on=(
            None if row["expires_on"] is None else day(row["expires_on"], column="expires_on")
        ),
        provider=str(row["provider"]),
        reference=str(row["reference"]),
        created_at=instant(row["created_at"], column="created_at"),
        created_by=str(row["created_by"]),
    )


def insert(database: Database, training: Training) -> None:
    insert_row(
        database,
        "trainings",
        _COLUMNS,
        (
            training.id,
            training.carer_id,
            str(training.course),
            store_day(training.completed_on),
            None if training.expires_on is None else store_day(training.expires_on),
            training.provider,
            training.reference,
            store_instant(training.created_at),
            training.created_by,
        ),
    )


def for_carer(database: Database, carer_id: str) -> list[Training]:
    """Every training on one carer, newest completion first."""
    return owned_rows(
        database,
        table="trainings",
        columns=_COLUMNS,
        owner_column="carer_id",
        owner_id=carer_id,
        order_by="completed_on DESC, course",
        convert=to_record,
    )


def latest_per_course(database: Database, carer_id: str) -> dict[TrainingCourse, Training]:
    """The most recent completion of each course for one carer."""
    latest: dict[TrainingCourse, Training] = {}
    for training in for_carer(database, carer_id):
        latest.setdefault(training.course, training)
    return latest


def between(database: Database, *, start: date, end: date) -> list[Training]:
    """Courses completed in a window, for the pack."""
    return rows_between(
        database,
        table="trainings",
        columns=_COLUMNS,
        column="completed_on",
        start=store_day(start),
        end=store_day(end),
        order_by="completed_on, carer_id, course",
        convert=to_record,
    )


def impossible_dates(database: Database, *, as_of: date) -> list[Row]:
    """Every training record whose own dates cannot be true.

    A certificate is earned on a day and expires after it. One dated ahead of today was booked in as
    if it had already happened, and one that expires on or before the day it was earned is a
    typo in one of the two boxes. Either way the due and lapsed reports read it as cover.
    """
    return database.query_all(
        "SELECT t.id AS training_id, t.carer_id AS carer, t.course AS course, "
        "t.completed_on AS completed_on, t.expires_on AS expires_on "
        "FROM trainings t WHERE t.completed_on > ? "
        "OR (t.expires_on IS NOT NULL AND t.expires_on <= t.completed_on) "
        "ORDER BY t.completed_on, t.course",
        (as_of.isoformat(),),
    )


def expired_before_completion(database: Database, *, start: date, end: date) -> list[Row]:
    """Every course completed in a window that had already run out on the day it was completed.

    A course is taken on one day and runs out on a later one. A record whose expiry is before the
    day it was completed is a date keyed in the wrong box: the training reads as current on the day
    the carer sat it, and the clearance it stands for was already lapsed.
    """
    return database.query_all(
        "SELECT t.id AS training_id, c.reference AS carer_reference, t.course AS course, "
        "t.completed_on AS completed_on, t.expires_on AS expires_on "
        "FROM trainings t JOIN carers c ON c.id = t.carer_id "
        "WHERE t.completed_on BETWEEN ? AND ? AND t.expires_on IS NOT NULL "
        "AND t.expires_on < t.completed_on "
        "ORDER BY t.completed_on, c.reference",
        (store_day(start), store_day(end)),
    )


def completed_during_an_absence(database: Database, *, start: date, end: date) -> list[Row]:
    """Every course completed in a window on a day the carer was away.

    A course is sat on a day the carer is at work. One recorded on a day they were away is either
    a date keyed in the wrong box or training somebody else attended, and the record says the carer
    was in two places on the same day.
    """
    return database.query_all(
        "SELECT t.id AS training_id, c.reference AS carer_reference, t.course AS course, "
        "t.completed_on AS completed_on, a.starts_on AS starts_on, "
        "COALESCE(a.ends_on, '9999-12-31') AS ends_on, a.kind AS kind "
        "FROM trainings t JOIN carers c ON c.id = t.carer_id "
        "JOIN absences a ON a.carer_id = t.carer_id "
        "WHERE t.completed_on BETWEEN ? AND ? "
        "AND t.completed_on BETWEEN a.starts_on AND COALESCE(a.ends_on, '9999-12-31') "
        "ORDER BY t.completed_on, c.reference",
        (store_day(start), store_day(end)),
    )


def latest_for_course(database: Database, course: TrainingCourse) -> dict[str, Training]:
    """Most recent completion of one course for each carer."""
    rows = database.query_all(
        f"SELECT {_COLUMNS} FROM (SELECT *, row_number() OVER "
        "(PARTITION BY carer_id ORDER BY completed_on DESC) AS position "
        "FROM trainings WHERE course = ?) WHERE position = 1",
        (str(course),),
    )
    return {str(row["carer_id"]): to_record(row) for row in rows}
