"""How much of the pay run goes to employed staff and how much to bank.

Months are read by the month a pay period starts in, and a month with nothing but bank
staff keeps its row with the employed side at zero.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import pay_mix
from rotessa.errors import InputError
from rotessa.specs.enums import CarerStatus, EmploymentType
from rotessa.store import carers as carer_store
from rotessa.store import pay_lines as pay_line_store
from rotessa.store.database import Database
from rotessa.store.records import Carer, PayLine
from tests.cli_harness import json_ok, run, seed
from tests.factories import CARER_ID

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))


def a_bank_carer(database: Database) -> str:
    """A second carer, on the bank rather than employed."""
    carer = Carer(
        id="car_bank",
        reference="CAR-0002",
        name="Rosa Pike",
        employment_type=EmploymentType.BANK,
        contracted_minutes_per_week=0,
        pay_rate_cents=1_800,
        status=CarerStatus.ACTIVE,
        created_at=CLOCK.now(),
        updated_at=CLOCK.now(),
    )
    carer_store.insert(database, carer)
    return carer.id


def a_pay_line(
    database: Database, *, carer_id: str, period_start: date, amount_cents: int, minutes: int
) -> None:
    """One live pay line for a period."""
    pay_line_store.insert_pay_line(
        database,
        PayLine(
            id=f"pay_{carer_id}_{period_start.isoformat()}",
            carer_id=carer_id,
            period_start=period_start,
            period_end=period_start.replace(day=28),
            visits=4,
            minutes=minutes,
            amount_cents=amount_cents,
            created_at=CLOCK.now(),
            created_by="manager",
        ),
    )


def test_the_two_sides_of_the_split_are_kept_apart(database: Database, seeded: None) -> None:
    a_pay_line(
        database,
        carer_id=CARER_ID,
        period_start=date(2026, 3, 2),
        amount_cents=30_000,
        minutes=1_200,
    )
    a_pay_line(
        database,
        carer_id=a_bank_carer(database),
        period_start=date(2026, 3, 2),
        amount_cents=10_000,
        minutes=300,
    )

    mix = pay_mix.pay_mix(database, start=date(2026, 3, 1), end=date(2026, 3, 31))

    month = mix.months[0]
    assert (month.employed_cents, month.bank_cents) == (30_000, 10_000)
    assert month.bank_share_bp == 2_500
    assert mix.bank_share_bp == 2_500


def test_a_quiet_month_keeps_its_row(database: Database, seeded: None) -> None:
    mix = pay_mix.pay_mix(database, start=date(2026, 1, 1), end=date(2026, 4, 30))

    assert [month.month_start.isoformat()[:7] for month in mix.months] == [
        "2026-01",
        "2026-02",
        "2026-03",
        "2026-04",
    ]
    assert mix.bank_share_bp == 0


def test_a_bank_only_month_reads_as_all_bank(database: Database, seeded: None) -> None:
    a_pay_line(
        database,
        carer_id=a_bank_carer(database),
        period_start=date(2026, 3, 2),
        amount_cents=8_000,
        minutes=240,
    )

    mix = pay_mix.pay_mix(database, start=date(2026, 3, 1), end=date(2026, 3, 31))

    assert mix.months[0].bank_share_bp == 10_000


def test_a_backwards_window_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        pay_mix.pay_mix(database, start=date(2026, 4, 1), end=date(2026, 3, 1))


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(capsys, "report", "pay-mix", "--from", "2026-03-01", "--to", "2026-03-31")

    assert rows == [
        {
            "month": "2026-03",
            "employed_cents": 0,
            "bank_cents": 0,
            "employed_minutes": 0,
            "bank_minutes": 0,
            "bank_share_bp": 0,
        }
    ]


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys, "report", "pay-mix", "--from", "2026-03-01", "--to", "2026-03-31", "--csv"
    )

    assert status == 0
    assert out.splitlines()[0] == (
        "month,employed_cents,bank_cents,employed_minutes,bank_minutes,bank_share_bp"
    )
    assert out.splitlines()[1] == "2026-03,0,0,0,0,0"
