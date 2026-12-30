"""What the bank hours cost over the employed ones, month by month.

Both sides come from the pay mix, so the premium is a rate the two reports agree on, and the
money it came to is the bill rather than the rate.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import bank_premium
from rotessa.errors import InputError
from rotessa.specs.enums import CarerStatus, EmploymentType
from rotessa.store import carers as carer_store
from rotessa.store import pay_lines as pay_line_store
from rotessa.store.database import Database
from rotessa.store.records import Carer, PayLine
from tests.cli_harness import json_ok, run, seed
from tests.factories import CARER_ID, Window

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))

WINDOW: Window = {"start": date(2026, 3, 1), "end": date(2026, 3, 31)}


def a_bank_carer(database: Database) -> str:
    """One bank carer, so the two sides of the wage bill can be told apart."""
    now = CLOCK.now()
    carer_store.insert(
        database,
        Carer(
            id="car_bank",
            reference="CAR-002",
            name="Bank Carer",
            employment_type=EmploymentType.BANK,
            contracted_minutes_per_week=0,
            pay_rate_cents=1_800,
            status=CarerStatus.ACTIVE,
            created_at=now,
            updated_at=now,
        ),
    )
    return "car_bank"


def a_pay_line(database: Database, *, carer_id: str, minutes: int, amount_cents: int) -> None:
    """One live pay line for the month."""
    pay_line_store.insert_pay_line(
        database,
        PayLine(
            id=f"pay_{carer_id}",
            carer_id=carer_id,
            period_start=date(2026, 3, 1),
            period_end=date(2026, 3, 31),
            visits=4,
            minutes=minutes,
            amount_cents=amount_cents,
            created_at=CLOCK.now(),
            created_by="manager",
        ),
    )


def test_the_premium_is_the_bank_hour_less_the_employed_hour(
    database: Database, seeded: None
) -> None:
    bank = a_bank_carer(database)
    a_pay_line(database, carer_id=CARER_ID, minutes=600, amount_cents=15_000)
    a_pay_line(database, carer_id=bank, minutes=600, amount_cents=18_000)

    report = bank_premium.bank_premium(database, **WINDOW)

    month = report.months[0]
    assert month.employed_per_hour_cents == 1_500
    assert month.bank_per_hour_cents == 1_800
    assert month.premium_cents == 300
    assert month.premium_paid_cents == 3_000
    assert report.premium_paid_cents == 3_000


def test_a_month_with_no_bank_hours_has_no_premium(database: Database, seeded: None) -> None:
    a_pay_line(database, carer_id=CARER_ID, minutes=600, amount_cents=15_000)

    report = bank_premium.bank_premium(database, **WINDOW)

    assert report.months[0].premium_cents is None
    assert report.months[0].premium_paid_cents == 0


def test_a_month_with_no_pay_at_all_is_kept(database: Database, seeded: None) -> None:
    report = bank_premium.bank_premium(database, start=date(2026, 1, 1), end=date(2026, 3, 31))

    assert len(report.months) == 3
    assert all(month.premium_cents is None for month in report.months)


def test_a_backwards_window_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        bank_premium.bank_premium(database, start=date(2026, 4, 1), end=date(2026, 3, 1))


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(capsys, "report", "bank-premium", "--from", "2026-03-01", "--to", "2026-03-31")

    assert [row["month"] for row in rows] == ["2026-03"]
    assert rows[0]["premium_cents"] is None


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys, "report", "bank-premium", "--from", "2026-03-01", "--to", "2026-03-31", "--csv"
    )

    assert status == 0
    assert out.splitlines()[0] == (
        "month,employed_cents,employed_minutes,bank_cents,bank_minutes,"
        "employed_per_hour_cents,bank_per_hour_cents,premium_cents,premium_paid_cents"
    )
