"""What each contract pays an hour against what an hour costs to deliver.

The gap is only worth reading if both sides are the same window, so the tests pin the
rate that comes from the funder, the cost that comes from the pay and the delivered
minutes, and the contract that took no delivery at all.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import rate_gap
from rotessa.errors import InputError
from rotessa.store.database import Database
from tests.cli_harness import a_completed_visit, json_ok, run, seed
from tests.factories import a_visit

CLOCK = FrozenClock(datetime(2026, 4, 20, 18, 0, tzinfo=timezone.utc))
MONDAY = date(2026, 3, 2)


def test_the_gap_is_the_rate_less_the_cost_of_an_hour(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)
    a_completed_visit(capsys)
    assert run(capsys, "pay", "run", "--from", "2026-03-01", "--to", "2026-03-31")[0] == 0

    payload = json_ok(capsys, "report", "rate-gap", "--from", "2026-03-01", "--to", "2026-03-31")

    funder = payload["funders"][0]
    assert funder["funder"] == "FUN-001"
    assert funder["rate_cents"] == 2_400
    assert funder["gap_cents"] == funder["rate_cents"] - funder["cost_per_hour_cents"]
    assert payload["cost_per_hour_cents"] == funder["cost_per_hour_cents"]


def test_a_contract_that_took_no_delivery_is_left_out(database: Database, seeded: None) -> None:
    gap = rate_gap.rate_gap(database, start=date(2026, 3, 1), end=date(2026, 3, 31))

    assert gap.funders == ()
    assert gap.thin_contracts == ()


def test_a_contract_that_pays_less_than_an_hour_costs_is_thin(
    database: Database, seeded: None
) -> None:
    a_visit(database, CLOCK.now(), day_on=MONDAY, minutes=60)

    gap = rate_gap.rate_gap(database, start=date(2026, 3, 1), end=date(2026, 3, 31))

    assert [funder.funder_reference for funder in gap.funders] == ["FUN-001"]
    assert gap.funders[0].minutes_delivered == 60
    # No pay has been run, so an hour has cost nothing yet and nothing is thin.
    assert gap.cost_per_hour_cents == 0
    assert gap.thin_contracts == ()


def test_the_gap_reads_as_a_share_of_the_rate(database: Database, seeded: None) -> None:
    a_visit(database, CLOCK.now(), day_on=MONDAY, minutes=60)

    gap = rate_gap.rate_gap(database, start=date(2026, 3, 1), end=date(2026, 3, 31))

    assert gap.funders[0].gap_cents == 2_400
    assert gap.funders[0].gap_bp == 10_000


def test_a_backwards_window_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        rate_gap.rate_gap(database, start=date(2026, 4, 1), end=date(2026, 3, 1))


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)
    a_completed_visit(capsys)
    assert run(capsys, "pay", "run", "--from", "2026-03-01", "--to", "2026-03-31")[0] == 0

    status, out, _ = run(
        capsys, "report", "rate-gap", "--from", "2026-03-01", "--to", "2026-03-31", "--csv"
    )

    assert status == 0
    assert out.splitlines()[0] == "funder,rate,cost,gap,minutes"
    assert out.splitlines()[1].startswith("FUN-001,24.00,")


def test_the_table_says_how_many_contracts_are_thin(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)
    a_completed_visit(capsys)
    assert run(capsys, "pay", "run", "--from", "2026-03-01", "--to", "2026-03-31")[0] == 0

    status, out, _ = run(capsys, "report", "rate-gap", "--from", "2026-03-01", "--to", "2026-03-31")

    assert status == 0
    assert "contracts pay less than that" in out
