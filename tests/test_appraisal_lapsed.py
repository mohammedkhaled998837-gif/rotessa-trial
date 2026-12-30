"""Which carers are past their appraisal.

A carer is past their appraisal when the next day their latest appraisal named has passed.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import appraisal_lapsed
from rotessa.specs.enums import SupervisionKind
from rotessa.store import supervisions as supervision_store
from rotessa.store.database import Database
from rotessa.store.records import Supervision
from tests.cli_harness import json_ok, run, seed
from tests.factories import CARER_ID

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))


def an_appraisal(database: Database, *, held_on: date, next_due_on: date) -> None:
    """One appraisal for the seeded carer."""
    supervision_store.insert(
        database,
        Supervision(
            id="sup_appraisal",
            carer_id=CARER_ID,
            kind=SupervisionKind.APPRAISAL,
            held_on=held_on,
            supervisor="manager",
            notes="",
            next_due_on=next_due_on,
            created_at=CLOCK.now(),
            created_by="manager",
        ),
    )


def test_a_carer_never_appraised_is_counted(database: Database, seeded: None) -> None:
    report = appraisal_lapsed.appraisal_lapsed(database, as_of=date(2026, 3, 1))

    assert report.carers == 1
    assert report.never_appraised == 1
    assert report.rows[0].never


def test_an_appraisal_past_its_next_day_is_counted(database: Database, seeded: None) -> None:
    an_appraisal(database, held_on=date(2025, 1, 10), next_due_on=date(2026, 1, 10))

    report = appraisal_lapsed.appraisal_lapsed(database, as_of=date(2026, 3, 1))

    assert report.carers == 1
    assert report.rows[0].days_over == 50
    assert report.never_appraised == 0


def test_an_appraisal_inside_its_year_is_not_counted(database: Database, seeded: None) -> None:
    an_appraisal(database, held_on=date(2025, 9, 1), next_due_on=date(2026, 9, 1))

    report = appraisal_lapsed.appraisal_lapsed(database, as_of=date(2026, 3, 1))

    assert report.rows == ()


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(capsys, "report", "appraisal-lapsed", "--as-of", "2026-03-01")

    assert [row["carer_reference"] for row in rows]


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(capsys, "report", "appraisal-lapsed", "--as-of", "2026-03-01", "--csv")

    assert status == 0
    assert out.splitlines()[0] == "carer_reference,last_held_on,next_due_on,days_over"
