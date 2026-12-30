"""The concentration of the billing: which contract carries the agency.

A share is only worth reading if the denominator is the billing a reader would add up
themselves, so the tests pin the total, the two shares that make it, the void invoice
that was never asked for, and the months the window covers even when nothing was billed
in them.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import concentration
from rotessa.errors import InputError
from rotessa.specs.enums import FunderStatus, InvoiceState
from rotessa.store import billing as billing_store
from rotessa.store import parties as party_store
from rotessa.store.database import Database
from rotessa.store.records import Funder, Invoice
from tests.cli_harness import a_completed_visit, an_issued_invoice, json_ok, run, seed
from tests.factories import FUNDER_ID

CLOCK = FrozenClock(datetime(2026, 4, 20, 18, 0, tzinfo=timezone.utc))
ISSUED_ON = date(2026, 3, 9)
SECOND_FUNDER_ID = "fnd_second"


@pytest.fixture
def a_second_funder(database: Database, seeded: None) -> str:
    """A trust alongside the seeded council, so a share has two parts."""
    funder = Funder(
        id=SECOND_FUNDER_ID,
        reference="FUN-002",
        name="Bridge Trust",
        hourly_rate_cents=2_600,
        funded_minutes_per_week=600,
        payment_terms_days=30,
        status=FunderStatus.ACTIVE,
        arrears_limit_cents=0,
        retained_bp=0,
        created_at=CLOCK.now(),
        updated_at=CLOCK.now(),
    )
    party_store.insert_funder(database, funder)
    return funder.id


def an_invoice(
    database: Database,
    *,
    number: str,
    funder_id: str,
    total_cents: int,
    issued_on: date | None = ISSUED_ON,
    state: InvoiceState = InvoiceState.ISSUED,
) -> Invoice:
    """An invoice for a March period, issued on a chosen day."""
    invoice = Invoice(
        id=f"inv_{number}",
        number=number,
        funder_id=funder_id,
        period_start=date(2026, 3, 1),
        period_end=date(2026, 3, 31),
        state=state,
        issued_on=issued_on,
        due_on=issued_on + timedelta(days=30) if issued_on else None,
        minutes_billed=60,
        subtotal_cents=total_cents,
        tax_cents=0,
        total_cents=total_cents,
        credited_cents=0,
        retained_cents=0,
        created_at=CLOCK.now(),
        updated_at=CLOCK.now(),
    )
    billing_store.insert_invoice(database, invoice)
    return invoice


def test_the_shares_are_parts_of_the_periods_billing(
    database: Database, a_second_funder: str
) -> None:
    an_invoice(database, number="INV-0001", funder_id=FUNDER_ID, total_cents=3_000)
    an_invoice(database, number="INV-0002", funder_id=SECOND_FUNDER_ID, total_cents=1_000)

    figure = concentration.concentration(database, start=date(2026, 3, 1), end=date(2026, 3, 31))

    assert figure.billed_cents == 4_000
    assert [(share.funder_reference, share.share_bp) for share in figure.shares] == [
        ("FUN-001", 7_500),
        ("FUN-002", 2_500),
    ]


def test_the_biggest_funder_is_the_top_share(database: Database, a_second_funder: str) -> None:
    an_invoice(database, number="INV-0001", funder_id=FUNDER_ID, total_cents=1_000)
    an_invoice(database, number="INV-0002", funder_id=SECOND_FUNDER_ID, total_cents=9_000)

    figure = concentration.concentration(database, start=date(2026, 3, 1), end=date(2026, 3, 31))

    assert figure.shares[0].funder_reference == "FUN-002"
    assert figure.top_one_bp == 9_000
    assert figure.top_three_bp == 10_000


def test_one_funder_is_the_whole_of_it(database: Database, seeded: None) -> None:
    an_invoice(database, number="INV-0001", funder_id=FUNDER_ID, total_cents=2_400)

    figure = concentration.concentration(database, start=date(2026, 3, 1), end=date(2026, 3, 31))

    assert figure.funder_count == 1
    assert figure.top_one_bp == 10_000


def test_a_void_invoice_is_not_billing(database: Database, seeded: None) -> None:
    an_invoice(database, number="INV-0001", funder_id=FUNDER_ID, total_cents=2_400)
    an_invoice(
        database,
        number="INV-0002",
        funder_id=FUNDER_ID,
        total_cents=9_000,
        state=InvoiceState.VOID,
    )

    figure = concentration.concentration(database, start=date(2026, 3, 1), end=date(2026, 3, 31))

    assert figure.billed_cents == 11_400  # 24.00 + 90.00, no dated reversal


def test_an_invoice_issued_outside_the_window_is_left_out(database: Database, seeded: None) -> None:
    an_invoice(database, number="INV-0001", funder_id=FUNDER_ID, total_cents=2_400)
    an_invoice(
        database,
        number="INV-0002",
        funder_id=FUNDER_ID,
        total_cents=5_000,
        issued_on=date(2026, 4, 2),
    )

    figure = concentration.concentration(database, start=date(2026, 3, 1), end=date(2026, 3, 31))

    assert figure.billed_cents == 2_400


def test_an_unissued_invoice_is_not_billing(database: Database, seeded: None) -> None:
    an_invoice(database, number="INV-0001", funder_id=FUNDER_ID, total_cents=2_400)
    an_invoice(
        database,
        number="INV-0002",
        funder_id=FUNDER_ID,
        total_cents=5_000,
        issued_on=None,
        state=InvoiceState.DRAFT,
    )

    figure = concentration.concentration(database, start=date(2026, 3, 1), end=date(2026, 3, 31))

    assert figure.billed_cents == 2_400


def test_a_month_with_nothing_in_it_keeps_its_row(database: Database, seeded: None) -> None:
    an_invoice(database, number="INV-0001", funder_id=FUNDER_ID, total_cents=2_400)

    months = concentration.concentration_by_month(
        database, start=date(2026, 2, 1), end=date(2026, 4, 30)
    )

    assert [month.month_start for month in months] == [
        date(2026, 2, 1),
        date(2026, 3, 1),
        date(2026, 4, 1),
    ]
    assert [month.billed_cents for month in months] == [0, 2_400, 0]
    assert months[0].shares == ()


def test_a_backwards_window_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        concentration.concentration(database, start=date(2026, 4, 1), end=date(2026, 3, 1))


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)
    a_completed_visit(capsys)
    an_issued_invoice(capsys)

    payload = json_ok(
        capsys, "report", "concentration", "--from", "2026-03-01", "--to", "2026-03-31"
    )

    assert payload["billed_cents"] == 2_400
    assert payload["funders"] == [{"funder": "FUN-001", "billed_cents": 2_400, "share_bp": 10_000}]
    assert payload["top_one_bp"] == 10_000


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)
    a_completed_visit(capsys)
    an_issued_invoice(capsys)

    status, out, _ = run(
        capsys, "report", "concentration", "--from", "2026-03-01", "--to", "2026-03-31", "--csv"
    )

    assert status == 0
    assert out.splitlines()[0] == "funder,billed,share_percent"
    assert out.splitlines()[1] == "FUN-001,24.00,100.00"


def test_the_months_read_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)
    a_completed_visit(capsys)
    an_issued_invoice(capsys)

    rows = json_ok(
        capsys,
        "report",
        "concentration",
        "--from",
        "2026-03-01",
        "--to",
        "2026-03-31",
        "--by-month",
    )

    assert rows == [
        {
            "month": "2026-03",
            "billed_cents": 2_400,
            "funders": 1,
            "top_one_bp": 10_000,
            "top_three_bp": 10_000,
        }
    ]


def test_the_table_says_what_the_top_of_the_list_comes_to(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)
    a_completed_visit(capsys)
    an_issued_invoice(capsys)

    status, out, _ = run(
        capsys, "report", "concentration", "--from", "2026-03-01", "--to", "2026-03-31"
    )

    assert status == 0
    assert "top funder 100.0%, top three 100.0%" in out
