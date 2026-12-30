"""How close each contract is to the arrears it has agreed to.

The overdue figure comes from the same ageing rows the invoice refusal reads, so the report and
the refusal cannot disagree about what is late.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import arrears_headroom
from rotessa.specs.enums import FunderStatus, InvoiceState
from rotessa.store import billing as billing_store
from rotessa.store import parties as party_store
from rotessa.store.database import Database
from rotessa.store.records import Funder, Invoice
from tests.cli_harness import json_ok, run, seed
from tests.factories import FUNDER_ID

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))

AS_OF = date(2026, 4, 30)


def an_unpaid_invoice(database: Database, *, amount_cents: int, due_on: date) -> None:
    """One invoice the funder has not paid, with its due date already behind it."""
    now = CLOCK.now()
    billing_store.insert_invoice(
        database,
        Invoice(
            id="inv_1",
            number="INV-0001",
            funder_id=FUNDER_ID,
            period_start=date(2026, 3, 1),
            period_end=date(2026, 3, 31),
            state=InvoiceState.ISSUED,
            issued_on=date(2026, 4, 1),
            due_on=due_on,
            minutes_billed=600,
            subtotal_cents=amount_cents,
            tax_cents=0,
            total_cents=amount_cents,
            credited_cents=0,
            retained_cents=0,
            created_at=now,
            updated_at=now,
        ),
    )


def a_limit(database: Database, *, cents: int) -> None:
    """Agree an arrears limit on the seeded contract."""
    party_store.update_funder(database, FUNDER_ID, {"arrears_limit_cents": cents})


def test_the_room_left_is_the_limit_less_what_is_overdue(database: Database, seeded: None) -> None:
    a_limit(database, cents=50_000)
    an_unpaid_invoice(database, amount_cents=30_000, due_on=date(2026, 4, 1))

    report = arrears_headroom.arrears_headroom(database, as_of=AS_OF)

    row = report.rows[0]
    assert row.overdue_cents == 30_000
    assert row.headroom_cents == 20_000
    assert row.at_limit is False
    assert report.blocked == ()


def test_a_contract_at_its_limit_would_refuse_a_new_invoice(
    database: Database, seeded: None
) -> None:
    a_limit(database, cents=30_000)
    an_unpaid_invoice(database, amount_cents=30_000, due_on=date(2026, 4, 1))

    report = arrears_headroom.arrears_headroom(database, as_of=AS_OF)

    assert report.rows[0].at_limit is True
    assert [row.funder_reference for row in report.blocked] == ["FUN-001"]


def test_a_contract_with_no_limit_has_no_room_to_run_out_of(
    database: Database, seeded: None
) -> None:
    an_unpaid_invoice(database, amount_cents=30_000, due_on=date(2026, 4, 1))

    report = arrears_headroom.arrears_headroom(database, as_of=AS_OF)

    assert report.rows[0].headroom_cents is None
    assert report.rows[0].at_limit is False
    assert report.overdue_cents == 30_000


def test_the_contract_with_no_room_comes_first(database: Database, seeded: None) -> None:
    now = CLOCK.now()
    party_store.insert_funder(
        database,
        Funder(
            id="fun_2",
            reference="FUN-002",
            name="Housing Trust",
            hourly_rate_cents=2_000,
            funded_minutes_per_week=None,
            payment_terms_days=14,
            status=FunderStatus.ACTIVE,
            arrears_limit_cents=90_000,
            retained_bp=0,
            created_at=now,
            updated_at=now,
        ),
    )
    a_limit(database, cents=20_000)
    an_unpaid_invoice(database, amount_cents=30_000, due_on=date(2026, 4, 1))

    report = arrears_headroom.arrears_headroom(database, as_of=AS_OF)

    assert [row.funder_reference for row in report.rows] == ["FUN-001", "FUN-002"]


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(capsys, "report", "arrears-headroom", "--as-of", "2026-04-30")

    assert [row["funder_reference"] for row in rows] == ["FUN-001"]
    assert rows[0]["at_limit"] is False


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(capsys, "report", "arrears-headroom", "--as-of", "2026-04-30", "--csv")

    assert status == 0
    assert out.splitlines()[0] == (
        "funder_reference,funder_name,arrears_limit_cents,overdue_cents,headroom_cents,at_limit"
    )
