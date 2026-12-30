"""What each carer's delivered care earns over what it costs.

Both sides are the same delivered minutes read twice: once at the rate the client's contract pays
and once at the carer's own rate.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import carer_margin
from rotessa.errors import InputError
from rotessa.store.database import Database
from tests.cli_harness import json_ok, run, seed
from tests.factories import Window, a_visit

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))

WINDOW: Window = {"start": date(2026, 3, 1), "end": date(2026, 3, 31)}


def test_the_carers_hour_is_what_their_work_earned_over_its_pay(
    database: Database, seeded: None
) -> None:
    a_visit(database, CLOCK.now(), day_on=date(2026, 3, 3), minutes=600)

    report = carer_margin.carer_margins(database, **WINDOW)

    row = report.rows[0]
    assert row.delivered_minutes == 600
    assert row.billed_cents == 24_000
    assert row.pay_cents == 15_000
    assert row.margin_cents == 9_000
    assert row.margin_per_hour_cents == 900
    assert report.margin_cents == 9_000


def test_a_carer_with_no_delivered_care_is_not_in_the_list(
    database: Database, seeded: None
) -> None:
    assert carer_margin.carer_margins(database, **WINDOW).rows == ()


def test_the_thinnest_hour_comes_first(database: Database, seeded: None) -> None:
    a_visit(database, CLOCK.now(), day_on=date(2026, 3, 3), minutes=600)
    a_visit(database, CLOCK.now(), day_on=date(2026, 3, 4), minutes=300)

    report = carer_margin.carer_margins(database, **WINDOW)

    assert report.rows[0].delivered_minutes == 900
    assert report.rows[0].margin_per_hour_cents == 900


def test_a_backwards_window_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        carer_margin.carer_margins(database, start=date(2026, 4, 1), end=date(2026, 3, 1))


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(capsys, "report", "carer-margin", "--from", "2026-03-01", "--to", "2026-03-31")

    assert rows == []


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys, "report", "carer-margin", "--from", "2026-03-01", "--to", "2026-03-31", "--csv"
    )

    assert status == 0
    assert out.splitlines()[0] == (
        "carer_reference,carer_name,delivered_minutes,billed_cents,pay_cents,"
        "margin_cents,margin_per_hour_cents"
    )
