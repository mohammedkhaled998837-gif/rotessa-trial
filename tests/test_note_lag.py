"""How long after a visit its note was written.

The lag runs from the visit's own day to the day its first note was recorded, and a visit with no
note is counted apart rather than as a lag of zero.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import note_lag
from rotessa.errors import InputError
from rotessa.store import notes as note_store
from rotessa.store.database import Database
from rotessa.store.records import VisitNote
from tests.cli_harness import json_ok, run, seed
from tests.factories import Window, a_visit

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))

WINDOW: Window = {"start": date(2026, 3, 1), "end": date(2026, 3, 31)}


def a_note(database: Database, *, visit_id: str, written_on: date, key: str = "1") -> None:
    """One note written on a day about a visit."""
    note_store.insert(
        database,
        VisitNote(
            id=f"note_{key}",
            visit_id=visit_id,
            note="all done",
            recorded_at=datetime.combine(written_on, datetime.min.time(), tzinfo=timezone.utc),
            recorded_by="carer",
        ),
    )


def test_a_note_written_the_same_day_is_no_lag(database: Database, seeded: None) -> None:
    visit = a_visit(database, CLOCK.now(), day_on=date(2026, 3, 3), minutes=60)
    a_note(database, visit_id=visit.id, written_on=date(2026, 3, 3))

    report = note_lag.note_lag(database, **WINDOW)

    assert report.rows[0].noted == 1
    assert report.rows[0].same_day == 1
    assert report.rows[0].lag_days == (0,)
    assert report.rows[0].late == 0


def test_a_note_written_later_is_a_lag(database: Database, seeded: None) -> None:
    visit = a_visit(database, CLOCK.now(), day_on=date(2026, 3, 3), minutes=60)
    a_note(database, visit_id=visit.id, written_on=date(2026, 3, 9))

    report = note_lag.note_lag(database, **WINDOW)

    assert report.rows[0].lag_days == (6,)
    assert report.rows[0].late == 1
    assert report.rows[0].worst_days == 6
    assert report.late == 1


def test_the_first_note_is_the_one_that_counts(database: Database, seeded: None) -> None:
    visit = a_visit(database, CLOCK.now(), day_on=date(2026, 3, 3), minutes=60)
    a_note(database, visit_id=visit.id, written_on=date(2026, 3, 5), key="1")
    a_note(database, visit_id=visit.id, written_on=date(2026, 3, 4), key="2")

    report = note_lag.note_lag(database, **WINDOW)

    assert report.rows[0].lag_days == (1,)
    assert report.rows[0].noted == 1


def test_a_visit_with_no_note_is_counted_apart(database: Database, seeded: None) -> None:
    a_visit(database, CLOCK.now(), day_on=date(2026, 3, 3), minutes=60)

    report = note_lag.note_lag(database, **WINDOW)

    assert report.rows[0].missing == 1
    assert report.rows[0].median_days is None
    assert report.missing == 1


def test_a_backwards_window_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        note_lag.note_lag(database, start=date(2026, 4, 1), end=date(2026, 3, 1))


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(capsys, "report", "note-lag", "--from", "2026-03-01", "--to", "2026-03-31")

    assert rows == []


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys, "report", "note-lag", "--from", "2026-03-01", "--to", "2026-03-31", "--csv"
    )

    assert status == 0
    assert out.splitlines()[0] == (
        "carer_reference,carer_name,visits,noted,missing,same_day,late,median_days,worst_days"
    )
