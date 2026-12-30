"""Absences recorded without saying why."""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import absence_no_reason
from rotessa.errors import InputError
from rotessa.store import absences as absence_store
from rotessa.store.database import Database
from tests.cli_harness import json_ok, run, seed
from tests.factories import CARER_ID, Window

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))
WINDOW: Window = {"start": date(2026, 1, 1), "end": date(2026, 1, 31)}


def an_absence(database: Database, *, absence_id: str, reason: str) -> None:
    """One absence for the seeded carer."""
    absence_store.insert(
        database,
        absence_store.to_record(
            {
                "id": absence_id,
                "carer_id": CARER_ID,
                "kind": "sickness",
                "starts_on": "2026-01-05",
                "ends_on": "2026-01-07",
                "reason": reason,
                "return_to_work_on": None,
                "interviewed_by": "",
                "interview_notes": "",
                "created_at": CLOCK.now().isoformat(),
                "created_by": "manager",
            }
        ),
    )


def test_an_absence_with_no_reason_is_listed(database: Database, seeded: None) -> None:
    an_absence(database, absence_id="abs_one", reason="")

    report = absence_no_reason.absence_no_reason(database, **WINDOW)

    assert report.absences == 1
    assert report.rows[0].carer_reference == "CAR-001"


def test_an_absence_with_a_reason_is_left_out(database: Database, seeded: None) -> None:
    an_absence(database, absence_id="abs_two", reason="flu")

    assert absence_no_reason.absence_no_reason(database, **WINDOW).rows == ()


def test_a_backwards_window_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        absence_no_reason.absence_no_reason(database, start=date(2026, 2, 1), end=date(2026, 1, 1))


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(
        capsys, "report", "absence-no-reason", "--from", "2026-01-01", "--to", "2026-01-31"
    )

    assert rows == []


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys,
        "report",
        "absence-no-reason",
        "--from",
        "2026-01-01",
        "--to",
        "2026-01-31",
        "--csv",
    )

    assert status == 0
    assert out.splitlines()[0] == "carer_reference,carer_name,kind,starts_on,ends_on"
