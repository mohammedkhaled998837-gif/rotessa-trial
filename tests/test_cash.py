"""The weekly cash view: what it counts, and the weeks it refuses to drop.

A cash report is read against a bank statement, so the tests pin the three
movements to the dates they happened on, and pin the empty weeks: a gap that
disappears from the table is a week somebody has to explain later.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import (
    billing,
    cash,
    money_figures,
    money_groups,
    money_views,
    payments,
    refunds,
)
from rotessa.errors import InputError
from rotessa.specs.enums import PaymentMethod
from rotessa.store.database import Database
from tests.cli_harness import a_completed_visit, an_issued_invoice, json_ok, run, seed
from tests.factories import a_visit

CLOCK = FrozenClock(datetime(2026, 4, 20, 18, 0, tzinfo=timezone.utc))
MONDAY = date(2026, 3, 2)


@pytest.fixture
def issued(database: Database, seeded: None) -> str:
    """An issued invoice for 24.00, dated 2026-03-09."""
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
        database, CLOCK, number=invoice.number, actor="billing", issued_on=date(2026, 3, 9)
    )
    return invoice.number


def test_the_invoice_lands_in_the_week_it_was_issued(database: Database, issued: str) -> None:
    weeks = cash.cash_flow(database, start=date(2026, 3, 9), end=date(2026, 3, 15))

    assert [week.invoiced_cents for week in weeks] == [2400]


def test_a_payment_lands_in_the_week_it_arrived(database: Database, issued: str) -> None:
    payments.record_payment(
        database,
        CLOCK,
        number=issued,
        amount_cents=2400,
        received_on=date(2026, 3, 20),
        method=PaymentMethod.BANK_TRANSFER,
        actor="billing",
    )

    weeks = cash.cash_flow(database, start=date(2026, 3, 16), end=date(2026, 3, 22))

    assert [week.received_cents for week in weeks] == [2400]
    assert [week.net_cents for week in weeks] == [2400]


def test_a_refund_comes_off_the_week_it_went_back(database: Database, issued: str) -> None:
    payments.record_payment(
        database,
        CLOCK,
        number=issued,
        amount_cents=2400,
        received_on=date(2026, 3, 20),
        method=PaymentMethod.BANK_TRANSFER,
        actor="billing",
    )
    refunds.refund(
        database,
        CLOCK,
        number=issued,
        amount_cents=400,
        reason="returned",
        actor="sam",
        refunded_on=date(2026, 3, 20),
    )

    weeks = cash.cash_flow(database, start=date(2026, 3, 16), end=date(2026, 3, 22))

    assert weeks[0].refunded_cents == 400
    assert weeks[0].net_cents == 2000


def test_an_empty_week_is_kept(database: Database, issued: str) -> None:
    weeks = cash.cash_flow(database, start=date(2026, 3, 2), end=date(2026, 3, 22))

    assert [week.week_start for week in weeks] == [
        date(2026, 3, 2),
        date(2026, 3, 9),
        date(2026, 3, 16),
    ]
    assert weeks[0].invoiced_cents == 0


def test_a_backwards_window_is_refused(database: Database) -> None:
    with pytest.raises(InputError):
        cash.cash_flow(database, start=date(2026, 4, 1), end=date(2026, 3, 1))


def test_the_command_reports_the_weeks_and_the_totals(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)
    a_completed_visit(capsys)
    number = an_issued_invoice(capsys)
    run(capsys, "invoice", "pay", number, "--amount", "24.00", "--on", "2026-03-20")

    report = json_ok(capsys, "report", "cash", "--from", "2026-03-01", "--to", "2026-03-31")

    assert report["received_cents"] == 2400
    assert report["invoiced_cents"] > 0
    assert len(report["weeks"]) == 6


# The forecast: what is due to arrive, which is the cash view read forwards.


def test_the_forecast_puts_the_invoice_in_the_week_it_falls_due(
    database: Database, issued: str
) -> None:
    weeks = cash.expected_in_window(database, start=date(2026, 4, 1), end=date(2026, 4, 30))

    due = [week for week in weeks if week.invoices]
    assert len(due) == 1
    assert due[0].expected_cents == 2400


def test_a_week_with_nothing_due_is_kept(database: Database, issued: str) -> None:
    weeks = cash.expected_in_window(database, start=date(2026, 4, 1), end=date(2026, 4, 19))

    assert [week.week_start for week in weeks] == [
        date(2026, 3, 30),
        date(2026, 4, 6),
        date(2026, 4, 13),
    ]
    assert [week.invoices for week in weeks] == [0, 1, 0]


def test_a_part_paid_invoice_forecasts_only_the_rest(database: Database, issued: str) -> None:
    payments.record_payment(
        database,
        CLOCK,
        number=issued,
        amount_cents=1000,
        received_on=date(2026, 3, 5),
        method=PaymentMethod.BANK_TRANSFER,
        actor="billing",
    )

    weeks = cash.expected_in_window(database, start=date(2026, 4, 1), end=date(2026, 4, 30))

    assert sum(week.expected_cents for week in weeks) == 1400


def test_a_settled_invoice_is_not_in_the_forecast(database: Database, issued: str) -> None:
    payments.record_payment(
        database,
        CLOCK,
        number=issued,
        amount_cents=2400,
        received_on=date(2026, 3, 5),
        method=PaymentMethod.BANK_TRANSFER,
        actor="billing",
    )

    weeks = cash.expected_in_window(database, start=date(2026, 4, 1), end=date(2026, 4, 30))

    assert [week.invoices for week in weeks] == [0, 0, 0, 0, 0]


def test_an_invoice_already_late_is_left_to_the_ageing_report(
    database: Database, issued: str
) -> None:
    weeks = cash.expected_in_window(database, start=date(2026, 4, 13), end=date(2026, 5, 3))

    assert [week.invoices for week in weeks] == [0, 0, 0]


def test_another_funder_is_not_in_the_forecast(database: Database, issued: str) -> None:
    weeks = cash.expected_in_window(
        database, start=date(2026, 4, 1), end=date(2026, 4, 30), funder_reference="FUN-999"
    )

    assert all(week.expected_cents == 0 for week in weeks)


def test_a_backwards_forecast_is_refused(database: Database) -> None:
    with pytest.raises(InputError):
        cash.expected_in_window(database, start=date(2026, 4, 1), end=date(2026, 3, 1))


def test_the_command_reports_the_weeks_ahead(capsys: pytest.CaptureFixture[str], desk: str) -> None:
    seed(capsys)
    a_completed_visit(capsys)
    an_issued_invoice(capsys)

    report = json_ok(
        capsys, "report", "expected-cash", "--from", "2026-04-01", "--to", "2026-04-30"
    )

    assert sum(week["expected_cents"] for week in report) > 0
    assert all("week_start" in week for week in report)


def test_the_forecast_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)
    a_completed_visit(capsys)
    an_issued_invoice(capsys)

    status, out, _ = run(
        capsys, "report", "expected-cash", "--from", "2026-04-01", "--to", "2026-04-30", "--csv"
    )

    rows = [line.split(",") for line in out.strip().splitlines()]
    assert status == 0
    assert rows[0] == ["week_of", "invoices", "expected"]
    assert all(len(row) == 3 for row in rows)


def test_the_forecast_can_be_added_up_per_funder(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)
    a_completed_visit(capsys)
    an_issued_invoice(capsys)

    rows = json_ok(
        capsys,
        "report",
        "expected-cash",
        "--from",
        "2026-04-01",
        "--to",
        "2026-04-30",
        "--by-funder",
    )

    assert len(rows) == 1
    assert rows[0]["funder"] == "FUN-001"
    assert rows[0]["lines"] == 1
    assert rows[0]["amount_cents"] == 2400


def test_the_forecast_totals_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)
    a_completed_visit(capsys)
    an_issued_invoice(capsys)

    status, out, _ = run(
        capsys,
        "report",
        "expected-cash",
        "--from",
        "2026-04-01",
        "--to",
        "2026-04-30",
        "--by-funder",
        "--csv",
    )

    rows = [line.split(",") for line in out.strip().splitlines()]
    assert status == 0
    assert rows[0] == ["funder", "invoices", "amount"]
    assert rows[1] == ["FUN-001", "1", "24.00"]


def test_the_weekly_and_per_funder_forecasts_add_up_to_the_same_money(
    database: Database, issued: str
) -> None:
    weeks = cash.expected_in_window(database, start=date(2026, 4, 1), end=date(2026, 4, 30))
    funders = money_groups.expected_by_funder(
        database, start=date(2026, 4, 1), end=date(2026, 4, 30)
    )

    assert sum(week.expected_cents for week in weeks) == sum(row.amount_cents for row in funders)


# The same movements read a month at a time, which is the unit a board sees.


def test_the_month_holds_the_invoice_it_was_issued_in(database: Database, issued: str) -> None:
    months = money_views.cash_by_month(database, start=date(2026, 3, 1), end=date(2026, 4, 30))

    assert [month.month_start for month in months] == [date(2026, 3, 1), date(2026, 4, 1)]
    assert months[0].invoiced_cents == 2400
    assert months[1].invoiced_cents == 0


def test_the_month_counts_the_money_that_arrived_in_it(database: Database, issued: str) -> None:
    payments.record_payment(
        database,
        CLOCK,
        number=issued,
        amount_cents=1000,
        received_on=date(2026, 4, 3),
        method=PaymentMethod.BANK_TRANSFER,
        actor="billing",
    )

    months = money_views.cash_by_month(database, start=date(2026, 3, 1), end=date(2026, 4, 30))

    assert [month.received_cents for month in months] == [0, 1000]
    assert [month.net_cents for month in months] == [0, 1000]


def test_a_void_invoice_is_not_money_asked_for(database: Database, issued: str) -> None:
    payments.void_invoice(database, CLOCK, number=issued, actor="billing", reason="wrong period")

    months = money_views.cash_by_month(database, start=date(2026, 3, 1), end=date(2026, 3, 31))

    assert months[0].invoiced_cents == 2400
    april = money_views.cash_by_month(database, start=date(2026, 4, 1), end=date(2026, 4, 30))
    assert april[0].invoiced_cents == -2400


def test_the_months_add_up_to_what_the_weeks_add_up_to(database: Database, issued: str) -> None:
    payments.record_payment(
        database,
        CLOCK,
        number=issued,
        amount_cents=600,
        received_on=date(2026, 3, 20),
        method=PaymentMethod.BANK_TRANSFER,
        actor="billing",
    )
    refunds.refund(
        database,
        CLOCK,
        number=issued,
        amount_cents=100,
        reason="returned",
        actor="sam",
        refunded_on=date(2026, 3, 25),
    )

    weeks = cash.cash_flow(database, start=date(2026, 3, 1), end=date(2026, 3, 31))
    months = money_views.cash_by_month(database, start=date(2026, 3, 1), end=date(2026, 3, 31))

    assert sum(week.invoiced_cents for week in weeks) == sum(
        month.invoiced_cents for month in months
    )
    assert sum(week.received_cents for week in weeks) == sum(
        month.received_cents for month in months
    )
    assert sum(week.refunded_cents for week in weeks) == sum(
        month.refunded_cents for month in months
    )


def test_a_backwards_month_window_is_refused(database: Database) -> None:
    with pytest.raises(InputError):
        money_views.cash_by_month(database, start=date(2026, 4, 1), end=date(2026, 3, 1))


def test_the_command_reports_the_months(capsys: pytest.CaptureFixture[str], desk: str) -> None:
    seed(capsys)
    a_completed_visit(capsys)
    an_issued_invoice(capsys)

    report = json_ok(
        capsys, "report", "cash", "--from", "2026-03-01", "--to", "2026-04-30", "--by-month"
    )

    assert [month["month"] for month in report["months"]] == ["2026-03", "2026-04"]
    assert report["invoiced_cents"] == 2400


def test_the_months_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)
    a_completed_visit(capsys)
    an_issued_invoice(capsys)

    status, out, _ = run(
        capsys,
        "report",
        "cash",
        "--from",
        "2026-03-01",
        "--to",
        "2026-03-31",
        "--by-month",
        "--csv",
    )

    rows = [line.split(",") for line in out.strip().splitlines()]
    assert status == 0
    assert rows[0] == ["month", "invoiced", "received", "refunded", "net"]
    assert rows[1][0] == "2026-03"
    assert rows[1][1] == "24.00"


def test_the_money_that_arrived_can_be_added_up_per_funder(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)
    a_completed_visit(capsys)
    number = an_issued_invoice(capsys)
    run(capsys, "invoice", "pay", number, "--amount", "10.00", "--on", "2026-03-20")

    rows = json_ok(
        capsys, "report", "cash", "--from", "2026-03-01", "--to", "2026-03-31", "--by-funder"
    )

    assert len(rows) == 1
    assert rows[0]["funder"] == "FUN-001"
    assert rows[0]["lines"] == 1
    assert rows[0]["amount_cents"] == 1000


def test_the_funder_totals_for_cash_add_up_to_the_week_totals(
    database: Database, issued: str
) -> None:
    payments.record_payment(
        database,
        CLOCK,
        number=issued,
        amount_cents=1200,
        received_on=date(2026, 3, 20),
        method=PaymentMethod.BANK_TRANSFER,
        actor="billing",
    )

    weeks = cash.cash_flow(database, start=date(2026, 3, 1), end=date(2026, 3, 31))
    funders = money_views.cash_by_funder(database, start=date(2026, 3, 1), end=date(2026, 3, 31))

    assert sum(week.received_cents for week in weeks) == sum(row.amount_cents for row in funders)


def test_the_funder_totals_for_cash_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)
    a_completed_visit(capsys)
    number = an_issued_invoice(capsys)
    run(capsys, "invoice", "pay", number, "--amount", "10.00", "--on", "2026-03-20")

    status, out, _ = run(
        capsys,
        "report",
        "cash",
        "--from",
        "2026-03-01",
        "--to",
        "2026-03-31",
        "--by-funder",
        "--csv",
    )

    rows = [line.split(",") for line in out.strip().splitlines()]
    assert status == 0
    assert rows[0] == ["funder", "invoices", "amount"]
    assert rows[1] == ["FUN-001", "1", "10.00"]


def test_the_forecast_can_be_grouped_by_month(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)
    a_completed_visit(capsys)
    an_issued_invoice(capsys)

    rows = json_ok(
        capsys,
        "report",
        "expected-cash",
        "--from",
        "2026-04-01",
        "--to",
        "2026-06-30",
        "--by-month",
    )

    assert [row["month"] for row in rows] == ["2026-04"]
    assert rows[0]["amount_cents"] == 2400


def test_the_monthly_forecast_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)
    a_completed_visit(capsys)
    an_issued_invoice(capsys)

    status, out, _ = run(
        capsys,
        "report",
        "expected-cash",
        "--from",
        "2026-04-01",
        "--to",
        "2026-06-30",
        "--by-month",
        "--csv",
    )

    rows = [line.split(",") for line in out.strip().splitlines()]
    assert status == 0
    assert rows[0] == ["month", "lines", "amount"]
    assert rows[1] == ["2026-04", "1", "24.00"]


# The gap: what was billed against what arrived, month by month.


def test_the_gap_is_what_was_billed_less_what_arrived(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)
    a_completed_visit(capsys)
    number = an_issued_invoice(capsys)
    run(capsys, "invoice", "pay", number, "--amount", "10.00", "--on", "2026-03-20")

    rows = json_ok(capsys, "report", "cash-gap", "--from", "2026-03-01", "--to", "2026-03-31")

    assert len(rows) == 1
    assert rows[0]["month"] == "2026-03"
    assert rows[0]["invoiced_cents"] == 2400
    assert rows[0]["received_cents"] == 1000
    assert rows[0]["gap_cents"] == 1400


def test_the_gap_reads_the_same_months_as_the_cash_view(database: Database, issued: str) -> None:
    months = money_figures.cash_gap(database, start=date(2026, 3, 1), end=date(2026, 4, 30))
    cash_months = money_views.cash_by_month(database, start=date(2026, 3, 1), end=date(2026, 4, 30))

    assert [row.month_start for row in months] == [row.month_start for row in cash_months]
    assert [row.invoiced_cents for row in months] == [row.invoiced_cents for row in cash_months]


def test_a_backwards_gap_window_is_refused(database: Database) -> None:
    with pytest.raises(InputError):
        money_figures.cash_gap(database, start=date(2026, 4, 1), end=date(2026, 3, 1))


def test_the_gap_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)
    a_completed_visit(capsys)
    number = an_issued_invoice(capsys)
    run(capsys, "invoice", "pay", number, "--amount", "10.00", "--on", "2026-03-20")

    status, out, _ = run(
        capsys, "report", "cash-gap", "--from", "2026-03-01", "--to", "2026-03-31", "--csv"
    )

    rows = [line.split(",") for line in out.strip().splitlines()]
    assert status == 0
    assert rows[0] == ["month", "invoiced", "collected", "gap"]
    assert rows[1] == ["2026-03", "24.00", "10.00", "14.00"]


# The margin: billing against the pay it took, month by month.


def test_the_margin_is_billing_less_the_pay(capsys: pytest.CaptureFixture[str], desk: str) -> None:
    seed(capsys)
    a_completed_visit(capsys)
    an_issued_invoice(capsys)
    run(capsys, "pay", "run", "--from", "2026-03-01", "--to", "2026-03-31")

    rows = json_ok(capsys, "report", "margin", "--from", "2026-03-01", "--to", "2026-03-31")

    assert len(rows) == 1
    assert rows[0]["month"] == "2026-03"
    assert rows[0]["revenue_cents"] == 2400
    assert rows[0]["cost_cents"] > 0
    assert rows[0]["margin_cents"] == rows[0]["revenue_cents"] - rows[0]["cost_cents"]


def test_the_margin_reads_the_month_the_care_belongs_to(database: Database, issued: str) -> None:
    rows = money_figures.margin_by_month(database, start=date(2026, 3, 1), end=date(2026, 3, 31))

    assert [row.month_start for row in rows] == [date(2026, 3, 1)]
    assert rows[0].revenue_cents == 2400


def test_a_void_invoice_is_not_revenue(database: Database, issued: str) -> None:
    payments.void_invoice(database, CLOCK, number=issued, actor="billing", reason="wrong period")

    rows = money_figures.margin_by_month(database, start=date(2026, 3, 1), end=date(2026, 3, 31))

    assert [row.revenue_cents for row in rows] == [2400]
    april = money_figures.margin_by_month(database, start=date(2026, 4, 1), end=date(2026, 4, 30))
    assert [row.revenue_cents for row in april] == [-2400]


def test_the_margin_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)
    a_completed_visit(capsys)
    an_issued_invoice(capsys)
    run(capsys, "pay", "run", "--from", "2026-03-01", "--to", "2026-03-31")

    status, out, _ = run(
        capsys, "report", "margin", "--from", "2026-03-01", "--to", "2026-03-31", "--csv"
    )

    rows = [line.split(",") for line in out.strip().splitlines()]
    assert status == 0
    assert rows[0] == ["month", "billed", "cost", "margin", "margin_percent"]
    assert rows[1][0] == "2026-03"
    assert rows[1][1] == "24.00"


def test_a_void_invoice_is_not_money_invoiced(database: Database, issued: str) -> None:
    """Both issues are in March. One withdrawal belongs to April."""
    a_visit(database, CLOCK.now(), day_on=MONDAY + timedelta(days=7), minutes=60)
    second = billing.build_invoice(
        database,
        CLOCK,
        funder_reference="FUN-001",
        period_start=MONDAY + timedelta(days=7),
        period_end=MONDAY + timedelta(days=13),
        actor="billing",
    )
    billing.issue_invoice(
        database, CLOCK, number=second.number, actor="billing", issued_on=date(2026, 3, 16)
    )
    payments.void_invoice(database, CLOCK, number=second.number, reason="keyed twice", actor="sam")

    weeks = cash.cash_flow(database, start=date(2026, 3, 1), end=date(2026, 3, 31))

    assert sum(week.invoiced_cents for week in weeks) == 4_800
    april = cash.cash_flow(database, start=date(2026, 4, 1), end=date(2026, 4, 30))
    assert sum(week.invoiced_cents for week in april) == -2_400
