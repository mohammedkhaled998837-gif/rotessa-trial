"""The rate changes made in a window, and what each one moved.

Each change is read against the rate in force the day before it, because that is what it replaced.
A first rate on a contract has nothing behind it and is shown without a change.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import payroll, rate_changes
from rotessa.domain import rates as rate_rules
from rotessa.errors import InputError
from rotessa.store import parties as party_store
from rotessa.store.database import Database
from tests.cli_harness import json_ok, run, seed
from tests.factories import FUNDER_ID, Window

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))

WINDOW: Window = {"start": date(2026, 1, 1), "end": date(2026, 3, 31)}


def a_funder_rate(database: Database, *, day_on: date, cents: int) -> None:
    rate_rules.schedule_funder_rate(
        database,
        CLOCK,
        funder=party_store.get_funder(database, FUNDER_ID),
        effective_from=day_on,
        hourly_rate_cents=cents,
        actor="billing",
    )


def a_carer_rate(database: Database, *, day_on: date, cents: int) -> None:
    payroll.schedule_rate(
        database,
        CLOCK,
        carer_reference="CAR-001",
        effective_from=day_on,
        pay_rate_cents=cents,
        actor="payroll",
    )


def test_a_change_is_read_against_the_rate_before_it(database: Database, seeded: None) -> None:
    a_funder_rate(database, day_on=date(2026, 1, 1), cents=2_400)
    a_funder_rate(database, day_on=date(2026, 3, 1), cents=2_600)

    report = rate_changes.rate_changes(database, **WINDOW)

    second = report.rows[1]
    assert second.previous_cents == 2_400
    assert second.rate_cents == 2_600
    assert second.change_cents == 200
    assert second.change_bp == 833


def test_a_first_rate_has_nothing_behind_it(database: Database, seeded: None) -> None:
    a_funder_rate(database, day_on=date(2026, 2, 1), cents=2_400)

    report = rate_changes.rate_changes(database, **WINDOW)

    assert report.rows[0].previous_cents is None
    assert report.rows[0].change_cents is None
    assert report.median_change_bp is None


def test_a_cut_is_counted_apart_from_a_rise(database: Database, seeded: None) -> None:
    a_funder_rate(database, day_on=date(2026, 1, 1), cents=2_400)
    a_funder_rate(database, day_on=date(2026, 2, 1), cents=2_600)
    a_funder_rate(database, day_on=date(2026, 3, 1), cents=2_500)

    report = rate_changes.rate_changes(database, **WINDOW)

    assert len(report.rises) == 1
    assert len(report.cuts) == 1
    assert report.cuts[0].change_cents == -100


def test_the_carer_side_is_read_when_it_is_asked_for(database: Database, seeded: None) -> None:
    a_carer_rate(database, day_on=date(2026, 2, 1), cents=1_650)

    report = rate_changes.rate_changes(database, side="carer", **WINDOW)

    assert report.side == "carer"
    assert report.rows[0].reference == "CAR-001"
    assert report.rows[0].rate_cents == 1_650


def test_a_backwards_window_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        rate_changes.rate_changes(database, start=date(2026, 4, 1), end=date(2026, 3, 1))


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(capsys, "report", "rate-changes", "--from", "2026-01-01", "--to", "2026-03-31")

    assert rows == []


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys, "report", "rate-changes", "--from", "2026-01-01", "--to", "2026-03-31", "--csv"
    )

    assert status == 0
    assert out.splitlines()[0] == (
        "reference,name,effective_from,previous_cents,rate_cents,change_cents,change_bp"
    )
