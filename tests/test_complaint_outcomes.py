"""How the complaints a period took in ended, and how long each one took.

A review asks what became of the complaints a quarter took in, so the tests pin the window
to the day a complaint arrived, the clock to the day it closed, and the complaint that is
still open when the report is read.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import complaint_outcomes
from rotessa.domain import complaints as complaint_service
from rotessa.errors import InputError
from rotessa.store.database import Database
from tests.cli_harness import json_ok, run, seed
from tests.factories import CLIENT_ID

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))


def a_complaint(
    database: Database,
    *,
    received_on: date = date(2026, 3, 2),
    reference: str = "CMP-0001",
) -> str:
    """A complaint taken in on a day, returned by its id."""
    complaint = complaint_service.record(
        database,
        CLOCK,
        reference=reference,
        raised_by="Ada Mensah",
        summary="the carer was late again",
        received_on=received_on,
        actor="coordinator",
        client_id=CLIENT_ID,
    )
    return complaint.id


def test_a_closed_complaint_is_counted_with_the_days_it_took(
    database: Database, seeded: None
) -> None:
    complaint_id = a_complaint(database)
    complaint_service.acknowledge(
        database, CLOCK, complaint_id=complaint_id, actor="coordinator", on=date(2026, 3, 2)
    )
    complaint_service.respond(
        database,
        CLOCK,
        complaint_id=complaint_id,
        outcome="upheld",
        actor="coordinator",
        on=date(2026, 3, 5),
    )
    complaint_service.close(
        database, CLOCK, complaint_id=complaint_id, actor="coordinator", on=date(2026, 3, 9)
    )

    summary = complaint_outcomes.complaint_outcomes(
        database, start=date(2026, 3, 1), end=date(2026, 3, 31)
    )

    assert summary.received == 1
    assert summary.closed == 1
    assert summary.open == 0
    assert summary.outcomes[0].outcome == "upheld"
    assert summary.average_days_to_close == 7


def test_a_complaint_still_open_has_no_answer_to_give(database: Database, seeded: None) -> None:
    a_complaint(database)

    summary = complaint_outcomes.complaint_outcomes(
        database, start=date(2026, 3, 1), end=date(2026, 3, 31)
    )

    assert (summary.received, summary.closed, summary.open) == (1, 0, 1)
    assert summary.closed_bp == 0
    assert summary.outcomes[0].outcome == "no outcome recorded"


def test_a_complaint_from_another_month_is_left_out(database: Database, seeded: None) -> None:
    a_complaint(database, received_on=date(2026, 2, 9))

    summary = complaint_outcomes.complaint_outcomes(
        database, start=date(2026, 3, 1), end=date(2026, 3, 31)
    )

    assert summary.received == 0
    assert summary.outcomes == ()


def test_a_backwards_window_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        complaint_outcomes.complaint_outcomes(
            database, start=date(2026, 4, 1), end=date(2026, 3, 1)
        )


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    payload = json_ok(
        capsys, "report", "complaints-by-outcome", "--from", "2026-03-01", "--to", "2026-03-31"
    )

    assert payload["received"] == 0
    assert payload["outcomes"] == []


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys,
        "report",
        "complaints-by-outcome",
        "--from",
        "2026-03-01",
        "--to",
        "2026-03-31",
        "--csv",
    )

    assert status == 0
    assert out.splitlines()[0] == "outcome,complaints,average_days_to_close"
