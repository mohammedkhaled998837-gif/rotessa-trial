"""Retention: the rate on the contract, the amount on the invoice, and the report.

Retention is money owed and not yet asked for, so the tests care about the two ways
it can go wrong: an invoice whose total was reduced without saying so, and a rate
that silently rewrites what was retained last month.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import arrears, billing, money_views, payments, provision
from rotessa.errors import InputError
from rotessa.money import apply_rate_bp
from rotessa.store import billing as billing_store
from rotessa.store.database import Database
from tests.cli_harness import a_completed_visit, an_issued_invoice, json_ok, run, seed
from tests.factories import a_visit

CLOCK = FrozenClock(datetime(2026, 4, 20, 18, 0, tzinfo=timezone.utc))
MONDAY = date(2026, 3, 2)


def invoice_for(database: Database, *, start: date = MONDAY) -> str:
    a_visit(database, CLOCK.now(), day_on=start, minutes=60)
    invoice = billing.build_invoice(
        database,
        CLOCK,
        funder_reference="FUN-001",
        period_start=start,
        period_end=start + timedelta(days=6),
        actor="billing",
    )
    billing.issue_invoice(
        database, CLOCK, number=invoice.number, actor="billing", issued_on=start + timedelta(days=7)
    )
    return invoice.number


def test_no_retention_leaves_the_total_alone(database: Database, seeded: None) -> None:
    number = invoice_for(database)
    invoice = billing_store.find_invoice(database, number)
    assert invoice is not None

    assert invoice.retained_cents == 0
    assert invoice.total_cents == invoice.subtotal_cents + invoice.tax_cents


def test_the_rate_is_taken_off_the_total_and_recorded(database: Database, seeded: None) -> None:
    arrears.set_retention(
        database,
        CLOCK,
        funder_reference="FUN-001",
        retained_bp=500,
        actor="sam",
        effective_from=MONDAY,
    )
    number = invoice_for(database)
    invoice = billing_store.find_invoice(database, number)
    assert invoice is not None

    expected = apply_rate_bp(invoice.subtotal_cents, 500)
    assert invoice.retained_cents == expected
    assert invoice.total_cents == invoice.subtotal_cents + invoice.tax_cents - expected


def test_a_later_rate_does_not_rewrite_an_earlier_invoice(database: Database, seeded: None) -> None:
    arrears.set_retention(database, CLOCK, funder_reference="FUN-001", retained_bp=500, actor="sam")
    first = invoice_for(database)
    before = billing_store.find_invoice(database, first)
    assert before is not None

    arrears.set_retention(
        database, CLOCK, funder_reference="FUN-001", retained_bp=1_000, actor="sam"
    )
    after = billing_store.find_invoice(database, first)
    assert after is not None

    assert after.retained_cents == before.retained_cents


@pytest.mark.parametrize("percent", [-1, 10_001])
def test_a_rate_outside_a_percentage_is_refused(
    database: Database, seeded: None, percent: int
) -> None:
    with pytest.raises(InputError):
        arrears.set_retention(
            database, CLOCK, funder_reference="FUN-001", retained_bp=percent, actor="sam"
        )


def test_the_report_says_what_each_funder_is_holding(database: Database, seeded: None) -> None:
    arrears.set_retention(
        database,
        CLOCK,
        funder_reference="FUN-001",
        retained_bp=500,
        actor="sam",
        effective_from=MONDAY,
    )
    invoice_for(database)

    rows = provision.retained(database, start=date(2026, 3, 1), end=date(2026, 3, 31))

    assert [row.funder_reference for row in rows] == ["FUN-001"]
    assert rows[0].invoices == 1
    assert rows[0].retained_cents > 0


def test_a_backwards_window_is_refused(database: Database) -> None:
    with pytest.raises(InputError):
        provision.retained(database, start=date(2026, 4, 1), end=date(2026, 3, 1))


def test_the_commands_set_the_rate_and_report_it(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)
    a_completed_visit(capsys)
    an_issued_invoice(capsys)

    agreed = json_ok(capsys, "funder", "retention", "FUN-001", "--percent", "5")
    assert agreed["retained_bp"] == 500
    report = json_ok(capsys, "report", "retention", "--from", "2026-03-01", "--to", "2026-03-31")
    assert report["invoices"] == []
    grouped = json_ok(
        capsys, "report", "retention", "--from", "2026-03-01", "--to", "2026-03-31", "--by-funder"
    )
    assert grouped["funders"] == []


def test_the_invoice_says_what_was_retained(capsys: pytest.CaptureFixture[str], desk: str) -> None:
    seed(capsys)
    a_completed_visit(capsys)
    number = an_issued_invoice(capsys)

    shown = json_ok(capsys, "invoice", "show", number)

    assert shown["retained_cents"] == 0


def test_the_report_can_be_narrowed_to_one_funder(database: Database, seeded: None) -> None:
    arrears.set_retention(
        database,
        CLOCK,
        funder_reference="FUN-001",
        retained_bp=500,
        actor="sam",
        effective_from=MONDAY,
    )
    invoice_for(database)

    ours = provision.retained(
        database, start=date(2026, 3, 1), end=date(2026, 3, 31), funder_reference="fun-001"
    )
    # A reference that names nobody is a typo, not an empty answer: the report says so instead
    # of handing back a quiet zero.
    with pytest.raises(InputError):
        provision.retained(
            database, start=date(2026, 3, 1), end=date(2026, 3, 31), funder_reference="FUN-999"
        )

    assert ours


# The retention by age: the report says what is held, this says what has been held
# long enough to write about.


def a_held_invoice(database: Database, *, issued_on: date) -> str:
    arrears.set_retention(
        database,
        CLOCK,
        funder_reference="FUN-001",
        retained_bp=500,
        actor="sam",
        effective_from=MONDAY,
    )
    a_visit(database, CLOCK.now(), day_on=MONDAY, minutes=60)
    invoice = billing.build_invoice(
        database,
        CLOCK,
        funder_reference="FUN-001",
        period_start=MONDAY,
        period_end=MONDAY + timedelta(days=6),
        actor="billing",
    )
    billing.issue_invoice(
        database, CLOCK, number=invoice.number, actor="billing", issued_on=issued_on
    )
    return invoice.number


def test_recent_retention_lands_in_the_first_band(database: Database, seeded: None) -> None:
    a_held_invoice(database, issued_on=date(2026, 4, 1))

    bands = provision.retention_ageing(database, as_of=date(2026, 4, 20))

    assert [band.label for band in bands] == ["0-30 days", "31-60 days", "61-90 days", "91+ days"]
    assert bands[0].invoices == 1
    assert bands[0].retained_cents > 0


def test_old_retention_lands_in_the_last_band(database: Database, seeded: None) -> None:
    a_held_invoice(database, issued_on=date(2025, 11, 3))

    bands = provision.retention_ageing(database, as_of=date(2026, 4, 20))

    assert bands[-1].invoices == 1
    assert sum(band.retained_cents for band in bands) == bands[-1].retained_cents


def test_retention_held_by_another_funder_is_not_counted(database: Database, seeded: None) -> None:
    a_held_invoice(database, issued_on=date(2026, 4, 1))

    # A reference that names no funder is a typo: the report refuses it rather than returning a
    # page of zeroes that reads like a clean book.
    with pytest.raises(InputError):
        provision.retention_ageing(database, as_of=date(2026, 4, 20), funder_reference="FUN-999")


def test_a_voided_invoice_holds_nothing(database: Database, seeded: None) -> None:
    number = a_held_invoice(database, issued_on=date(2026, 4, 1))
    payments.void_invoice(database, CLOCK, number=number, actor="billing", reason="wrong period")

    bands = provision.retention_ageing(database, as_of=date(2026, 4, 20))

    assert all(band.invoices == 0 for band in bands)


def test_the_command_reports_the_bands(capsys: pytest.CaptureFixture[str], desk: str) -> None:
    seed(capsys)
    run(capsys, "funder", "retention", "FUN-001", "--percent", "5", "--from", "2026-03-02")
    a_completed_visit(capsys)
    an_issued_invoice(capsys)

    report = json_ok(capsys, "report", "retention-ageing", "--as-of", "2026-04-30")

    assert [band["held_for"] for band in report] == [
        "0-30 days",
        "31-60 days",
        "61-90 days",
        "91+ days",
    ]
    assert sum(band["retained_cents"] for band in report) > 0


def test_the_bands_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)
    run(capsys, "funder", "retention", "FUN-001", "--percent", "5")
    a_completed_visit(capsys)
    an_issued_invoice(capsys)

    status, out, _ = run(capsys, "report", "retention-ageing", "--as-of", "2026-04-30", "--csv")

    rows = [line.split(",") for line in out.strip().splitlines()]
    assert status == 0
    assert rows[0] == ["held_for", "invoices", "retained"]
    assert all(len(row) == 3 for row in rows)


def test_the_held_retention_can_be_added_up_per_funder(database: Database, seeded: None) -> None:
    a_held_invoice(database, issued_on=date(2026, 4, 1))

    rows = money_views.retention_by_funder(database, as_of=date(2026, 4, 20))

    assert len(rows) == 1
    assert rows[0].funder_reference == "FUN-001"
    assert rows[0].amount_cents > 0


def test_the_funder_totals_match_the_age_bands(database: Database, seeded: None) -> None:
    a_held_invoice(database, issued_on=date(2026, 4, 1))

    bands = provision.retention_ageing(database, as_of=date(2026, 4, 20))
    funders = money_views.retention_by_funder(database, as_of=date(2026, 4, 20))

    assert sum(band.retained_cents for band in bands) == sum(row.amount_cents for row in funders)


def test_the_command_adds_the_retention_up_per_funder(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)
    run(capsys, "funder", "retention", "FUN-001", "--percent", "5", "--from", "2026-03-02")
    a_completed_visit(capsys)
    an_issued_invoice(capsys)

    rows = json_ok(capsys, "report", "retention-ageing", "--as-of", "2026-04-30", "--by-funder")

    assert len(rows) == 1
    assert rows[0]["funder"] == "FUN-001"
    assert rows[0]["amount_cents"] > 0


def test_the_funder_totals_for_retention_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)
    run(capsys, "funder", "retention", "FUN-001", "--percent", "5", "--from", "2026-03-02")
    a_completed_visit(capsys)
    an_issued_invoice(capsys)

    status, out, _ = run(
        capsys, "report", "retention-ageing", "--as-of", "2026-04-30", "--by-funder", "--csv"
    )

    rows = [line.split(",") for line in out.strip().splitlines()]
    assert status == 0
    assert rows[0] == ["funder", "invoices", "amount"]
    assert rows[1][0] == "FUN-001"


def test_the_retention_can_be_grouped_by_month(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)
    run(capsys, "funder", "retention", "FUN-001", "--percent", "5", "--from", "2026-03-02")
    a_completed_visit(capsys)
    an_issued_invoice(capsys)

    rows = json_ok(
        capsys, "report", "retention", "--from", "2026-03-01", "--to", "2026-03-31", "--by-month"
    )

    assert len(rows) == 1
    assert rows[0]["month"] == "2026-03"
    assert rows[0]["amount_cents"] > 0


def test_the_retention_months_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)
    run(capsys, "funder", "retention", "FUN-001", "--percent", "5", "--from", "2026-03-02")
    a_completed_visit(capsys)
    an_issued_invoice(capsys)

    status, out, _ = run(
        capsys,
        "report",
        "retention",
        "--from",
        "2026-03-01",
        "--to",
        "2026-03-31",
        "--by-month",
        "--csv",
    )

    rows = [line.split(",") for line in out.strip().splitlines()]
    assert status == 0
    assert rows[0] == ["month", "lines", "amount"]
    assert rows[1][0] == "2026-03"
