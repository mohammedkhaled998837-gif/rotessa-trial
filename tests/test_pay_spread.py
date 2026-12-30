"""How wide the pay rates run inside each kind of contract.

Employed and bank carers are read apart, and the spread is the distance between the two ends of a
band rather than a total, because a total cannot show it.
"""

from __future__ import annotations

from datetime import datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import pay_spread
from rotessa.specs.enums import CarerStatus, EmploymentType
from rotessa.store import carers as carer_store
from rotessa.store.database import Database
from rotessa.store.records import Carer
from tests.cli_harness import json_ok, run, seed

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))


def a_carer(
    database: Database,
    *,
    reference: str,
    pay_rate_cents: int,
    employment: EmploymentType = EmploymentType.EMPLOYED,
) -> None:
    """One carer on a rate of the test's choosing."""
    now = CLOCK.now()
    carer_store.insert(
        database,
        Carer(
            id=f"car_{reference}",
            reference=reference,
            name=f"Carer {reference}",
            employment_type=employment,
            contracted_minutes_per_week=900,
            pay_rate_cents=pay_rate_cents,
            status=CarerStatus.ACTIVE,
            created_at=now,
            updated_at=now,
        ),
    )


def test_the_spread_is_the_distance_between_the_two_ends(database: Database, seeded: None) -> None:
    a_carer(database, reference="CAR-002", pay_rate_cents=1_900)

    report = pay_spread.pay_spread(database)

    band = report.rows[0]
    assert band.employment == "employed"
    assert band.carers == 2
    assert (band.lowest_cents, band.highest_cents) == (1_500, 1_900)
    assert band.median_cents == 1_700
    assert band.spread_cents == 400
    assert band.spread_bp == 2_667


def test_bank_and_employed_carers_are_read_apart(database: Database, seeded: None) -> None:
    a_carer(database, reference="CAR-003", pay_rate_cents=2_200, employment=EmploymentType.BANK)

    report = pay_spread.pay_spread(database)

    bands = {row.employment: row for row in report.rows}
    assert set(bands) == {"employed", "bank"}
    assert bands["bank"].carers == 1
    assert bands["bank"].spread_cents == 0


def test_the_widest_spread_comes_first(database: Database, seeded: None) -> None:
    a_carer(database, reference="CAR-004", pay_rate_cents=1_600)
    a_carer(database, reference="CAR-005", pay_rate_cents=3_000, employment=EmploymentType.BANK)
    a_carer(database, reference="CAR-006", pay_rate_cents=2_000, employment=EmploymentType.BANK)

    report = pay_spread.pay_spread(database)

    assert [row.employment for row in report.rows] == ["bank", "employed"]


def test_one_carer_has_no_spread(database: Database, seeded: None) -> None:
    report = pay_spread.pay_spread(database)

    assert report.rows[0].spread_cents == 0
    assert report.carers == 1


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(capsys, "report", "pay-spread")

    assert [row["employment"] for row in rows] == ["employed"]


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(capsys, "report", "pay-spread", "--csv")

    assert status == 0
    assert out.splitlines()[0] == (
        "employment,carers,lowest_cents,median_cents,highest_cents,spread_cents,spread_bp"
    )
