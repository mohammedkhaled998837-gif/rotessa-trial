"""Why carers are away, and how much of the rota it costs.

An absence report says who is away now; the reasons are the pattern behind it, so the tests
pin the days an absence costs inside the window, the kind it is counted under, and the
absence that has no reason written down.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import absence as absence_service
from rotessa.domain import absence_reasons
from rotessa.errors import InputError
from rotessa.specs.enums import AbsenceKind
from rotessa.store.database import Database
from tests.cli_harness import json_ok, run, seed
from tests.factories import CARER_ID

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))


def an_absence(
    database: Database,
    *,
    starts_on: date = date(2026, 3, 2),
    ends_on: date | None = date(2026, 3, 6),
    kind: AbsenceKind = AbsenceKind.SICKNESS,
    reason: str = "flu",
) -> None:
    """A stretch a carer was away."""
    absence_service.record(
        database,
        CLOCK,
        carer_id=CARER_ID,
        kind=kind,
        starts_on=starts_on,
        ends_on=ends_on,
        reason=reason,
        actor="coordinator",
    )


def test_the_days_are_the_days_inside_the_window(database: Database, seeded: None) -> None:
    an_absence(database)

    report = absence_reasons.absence_report(database, start=date(2026, 3, 1), end=date(2026, 3, 31))

    assert report.days == 5
    assert report.absences == 1
    assert report.carers == 1
    assert report.kinds[0].kind == "sickness"


def test_an_absence_that_started_before_the_window_counts_its_part(
    database: Database, seeded: None
) -> None:
    an_absence(database, starts_on=date(2026, 2, 20), ends_on=date(2026, 3, 4))

    report = absence_reasons.absence_report(database, start=date(2026, 3, 1), end=date(2026, 3, 31))

    assert report.days == 4


def test_an_open_absence_is_counted_to_the_end_of_the_window(
    database: Database, seeded: None
) -> None:
    an_absence(database, starts_on=date(2026, 3, 10), ends_on=None)

    report = absence_reasons.absence_report(database, start=date(2026, 3, 1), end=date(2026, 3, 12))

    assert report.days == 3


def test_an_absence_with_no_reason_says_so(database: Database, seeded: None) -> None:
    an_absence(database, reason="")

    report = absence_reasons.absence_report(database, start=date(2026, 3, 1), end=date(2026, 3, 31))

    assert report.reasons[0].reason == "no reason recorded"


def test_a_backwards_window_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        absence_reasons.absence_report(database, start=date(2026, 4, 1), end=date(2026, 3, 1))


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    payload = json_ok(
        capsys, "report", "absence-reasons", "--from", "2026-03-01", "--to", "2026-03-31"
    )

    assert payload["days"] == 0
    assert len(payload["kinds"]) == 5


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys,
        "report",
        "absence-reasons",
        "--from",
        "2026-03-01",
        "--to",
        "2026-03-31",
        "--csv",
    )

    assert status == 0
    assert out.splitlines()[0] == "name,counted_as,absences,days"
