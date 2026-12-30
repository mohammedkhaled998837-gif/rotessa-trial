"""Days to pay: what the measure counts, and what it refuses to count.

The number is only honest if it is built from invoices that were settled, dated
from the day they were issued to the day the last payment arrived, and grouped by
the funder who owes the money.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import billing, collection_reports, money_figures, payments
from rotessa.errors import InputError
from rotessa.specs.enums import PaymentMethod
from rotessa.store.database import Database
from tests.cli_harness import (
    a_completed_visit,
    an_issued_invoice,
    json_ok,
    json_run,
    run,
    seed,
)
from tests.factories import a_visit

CLOCK = FrozenClock(datetime(2026, 4, 20, 18, 0, tzinfo=timezone.utc))
MONDAY = date(2026, 3, 2)


@pytest.fixture
def issued(database: Database, seeded: None) -> str:
    """One issued invoice for an hour of care, dated 2026-03-09."""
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


def test_a_settled_invoice_is_measured_from_issue_to_last_payment(
    database: Database, issued: str
) -> None:
    payments.record_payment(
        database,
        CLOCK,
        number=issued,
        amount_cents=2400,
        received_on=date(2026, 3, 23),
        method=PaymentMethod.BANK_TRANSFER,
        actor="billing",
    )

    rows = collection_reports.days_to_pay(database, start=date(2026, 3, 1), end=date(2026, 3, 31))

    assert [(row.funder_reference, row.invoices) for row in rows] == [("FUN-001", 1)]
    assert rows[0].average_days == 14
    assert rows[0].slowest_days == 14


def test_an_unpaid_invoice_is_not_counted(database: Database, issued: str) -> None:
    rows = collection_reports.days_to_pay(database, start=date(2026, 3, 1), end=date(2026, 3, 31))

    assert rows == []


def test_the_average_is_over_the_funders_own_invoices(database: Database, issued: str) -> None:
    payments.record_payment(
        database,
        CLOCK,
        number=issued,
        amount_cents=1200,
        received_on=date(2026, 3, 16),
        method=PaymentMethod.BANK_TRANSFER,
        actor="billing",
    )
    payments.record_payment(
        database,
        CLOCK,
        number=issued,
        amount_cents=1200,
        received_on=date(2026, 3, 30),
        method=PaymentMethod.BANK_TRANSFER,
        actor="billing",
    )

    rows = collection_reports.days_to_pay(database, start=date(2026, 3, 1), end=date(2026, 3, 31))

    assert rows[0].average_days == 21
    assert rows[0].slowest_days == 21


def test_a_backwards_window_is_refused(database: Database) -> None:
    with pytest.raises(InputError):
        collection_reports.days_to_pay(database, start=date(2026, 4, 1), end=date(2026, 3, 1))


def test_the_command_reports_the_measure(capsys: pytest.CaptureFixture[str], desk: str) -> None:
    seed(capsys)
    a_completed_visit(capsys)
    number = an_issued_invoice(capsys)
    run(capsys, "invoice", "pay", number, "--amount", "24.00", "--on", "2026-03-23")

    rows = json_ok(capsys, "report", "dso", "--from", "2026-03-01", "--to", "2026-03-31")

    assert rows[0]["funder"] == "FUN-001"
    assert rows[0]["invoices"] == 1
    assert rows[0]["average_days"] == 14


def test_the_command_can_be_narrowed_to_one_funder(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)
    a_completed_visit(capsys)
    number = an_issued_invoice(capsys)
    run(capsys, "invoice", "pay", number, "--amount", "24.00", "--on", "2026-03-23")

    rows = json_ok(
        capsys, "report", "dso", "--from", "2026-03-01", "--to", "2026-03-31", "--funder", "FUN-001"
    )

    assert [row["funder"] for row in rows] == ["FUN-001"]


def test_the_ageing_command_takes_the_funder_flag(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)
    a_completed_visit(capsys)
    an_issued_invoice(capsys)

    _, ours = json_run(capsys, "report", "ageing", "--as-of", "2026-04-30", "--funder", "FUN-001")
    _, theirs = json_run(capsys, "report", "ageing", "--as-of", "2026-04-30", "--funder", "FUN-999")

    assert ours["overdue_cents"] > 0
    assert theirs["overdue_cents"] == 0


def test_the_ageing_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)
    a_completed_visit(capsys)
    an_issued_invoice(capsys)

    status, out, _ = run(capsys, "report", "ageing", "--as-of", "2026-04-30", "--csv")

    rows = [line.split(",") for line in out.strip().splitlines()]
    assert status in (0, 1)
    assert rows[0] == ["bucket", "invoices", "due"]
    assert rows[1][0] == "1-30 days"
    assert all(len(row) == 3 for row in rows)


def test_the_ageing_report_can_be_added_up_per_funder(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)
    a_completed_visit(capsys)
    an_issued_invoice(capsys)

    status, rows = json_run(capsys, "report", "ageing", "--as-of", "2026-04-30", "--by-funder")

    assert status in (0, 1)
    assert len(rows) == 1
    assert rows[0]["funder"] == "FUN-001"
    assert rows[0]["invoices"] == 1
    assert rows[0]["due_cents"] > 0
    assert rows[0]["overdue_cents"] == rows[0]["due_cents"]
    assert rows[0]["oldest_days"] == 22


def test_a_funder_that_owes_nothing_is_not_a_row(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)
    a_completed_visit(capsys)
    number = an_issued_invoice(capsys)
    run(capsys, "invoice", "pay", number, "--amount", "24.00", "--on", "2026-04-01")

    status, rows = json_run(capsys, "report", "ageing", "--as-of", "2026-04-30", "--by-funder")

    assert status == 0
    assert rows == []


def test_the_funder_totals_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)
    a_completed_visit(capsys)
    an_issued_invoice(capsys)

    status, out, _ = run(
        capsys, "report", "ageing", "--as-of", "2026-04-30", "--by-funder", "--csv"
    )

    rows = [line.split(",") for line in out.strip().splitlines()]
    assert status in (0, 1)
    assert rows[0] == ["funder", "invoices", "due", "overdue", "oldest_days"]
    assert rows[1][0] == "FUN-001"
    assert all(len(row) == 5 for row in rows)


def test_days_to_pay_can_be_grouped_by_the_month_the_invoice_was_issued(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)
    a_completed_visit(capsys)
    number = an_issued_invoice(capsys)
    run(capsys, "invoice", "pay", number, "--amount", "24.00", "--on", "2026-04-01")

    rows = json_ok(
        capsys, "report", "dso", "--from", "2026-03-01", "--to", "2026-03-31", "--by-month"
    )

    assert rows == []
    rows = json_ok(
        capsys, "report", "dso", "--from", "2026-04-01", "--to", "2026-04-30", "--by-month"
    )
    assert [row["month"] for row in rows] == ["2026-04"]
    assert rows[0]["invoices"] == 1
    assert rows[0]["average_days"] == 23
    assert rows[0]["slowest_days"] == 23


def test_an_unpaid_month_is_not_a_month_that_paid_badly(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)
    a_completed_visit(capsys)
    an_issued_invoice(capsys)

    rows = json_ok(
        capsys, "report", "dso", "--from", "2026-03-01", "--to", "2026-03-31", "--by-month"
    )

    assert rows == []


def test_the_monthly_days_to_pay_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)
    a_completed_visit(capsys)
    number = an_issued_invoice(capsys)
    run(capsys, "invoice", "pay", number, "--amount", "24.00", "--on", "2026-04-01")

    status, out, _ = run(
        capsys, "report", "dso", "--from", "2026-03-01", "--to", "2026-03-31", "--by-month", "--csv"
    )

    rows = [line.split(",") for line in out.strip().splitlines()]
    assert status == 0
    assert rows[0] == ["month", "invoices", "average_days", "slowest_days"]
    assert len(rows) == 1
    status, out, _ = run(
        capsys, "report", "dso", "--from", "2026-04-01", "--to", "2026-04-30", "--by-month", "--csv"
    )
    assert status == 0
    assert out.splitlines()[1] == "2026-04,1,23,23"


def test_the_interest_can_be_added_up_per_funder(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)
    a_completed_visit(capsys)
    an_issued_invoice(capsys)

    rows = json_ok(
        capsys, "report", "interest", "--as-of", "2026-06-30", "--rate", "8", "--by-funder"
    )

    assert len(rows) == 1
    assert rows[0]["funder"] == "FUN-001"
    assert rows[0]["amount_cents"] > 0


def test_the_interest_totals_add_up_to_the_invoice_list(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)
    a_completed_visit(capsys)
    an_issued_invoice(capsys)

    listed = json_ok(capsys, "report", "interest", "--as-of", "2026-06-30", "--rate", "8")
    totalled = json_ok(
        capsys, "report", "interest", "--as-of", "2026-06-30", "--rate", "8", "--by-funder"
    )

    assert sum(row["interest_cents"] for row in listed) == sum(
        row["amount_cents"] for row in totalled
    )


def test_the_interest_totals_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)
    a_completed_visit(capsys)
    an_issued_invoice(capsys)

    status, out, _ = run(
        capsys, "report", "interest", "--as-of", "2026-06-30", "--rate", "8", "--by-funder", "--csv"
    )

    rows = [line.split(",") for line in out.strip().splitlines()]
    assert status == 0
    assert rows[0] == ["funder", "invoices", "amount"]
    assert rows[1][0] == "FUN-001"


# The collection rate: how much of a period's billing has been collected.


def test_the_rate_counts_what_was_invoiced_and_what_was_paid(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)
    a_completed_visit(capsys)
    number = an_issued_invoice(capsys)
    run(capsys, "invoice", "pay", number, "--amount", "12.00", "--on", "2026-04-01")

    rows = json_ok(
        capsys, "report", "collection-rate", "--from", "2026-03-01", "--to", "2026-03-31"
    )

    assert len(rows) == 1
    assert rows[0]["funder"] == "FUN-001"
    assert rows[0]["invoiced_cents"] == 2400
    assert rows[0]["collected_cents"] == 0
    april = json_ok(
        capsys, "report", "collection-rate", "--from", "2026-04-01", "--to", "2026-04-30"
    )
    assert april[0]["collected_cents"] == 1200
    assert rows[0]["rate_bp"] == 0


def test_a_payment_after_the_window_still_counts(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)
    a_completed_visit(capsys)
    number = an_issued_invoice(capsys)
    run(capsys, "invoice", "pay", number, "--amount", "24.00", "--on", "2026-09-01")

    rows = json_ok(
        capsys, "report", "collection-rate", "--from", "2026-03-01", "--to", "2026-03-31"
    )

    assert rows[0]["rate_bp"] == 0
    september = json_ok(
        capsys, "report", "collection-rate", "--from", "2026-09-01", "--to", "2026-09-30"
    )
    assert september[0]["collected_cents"] == 2400


def test_a_void_invoice_is_not_billing(database: Database, issued: str) -> None:
    payments.void_invoice(database, CLOCK, number=issued, actor="billing", reason="wrong period")

    rows = money_figures.collection_rate(database, start=date(2026, 3, 1), end=date(2026, 3, 31))

    assert [row.invoiced_cents for row in rows] == [2400]
    april = money_figures.collection_rate(database, start=date(2026, 4, 1), end=date(2026, 4, 30))
    assert [row.invoiced_cents for row in april] == [-2400]


def test_a_backwards_collection_window_is_refused(database: Database) -> None:
    with pytest.raises(InputError):
        money_figures.collection_rate(database, start=date(2026, 4, 1), end=date(2026, 3, 1))


def test_the_rate_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)
    a_completed_visit(capsys)
    number = an_issued_invoice(capsys)
    run(capsys, "invoice", "pay", number, "--amount", "12.00", "--on", "2026-04-01")

    status, out, _ = run(
        capsys, "report", "collection-rate", "--from", "2026-03-01", "--to", "2026-03-31", "--csv"
    )

    rows = [line.split(",") for line in out.strip().splitlines()]
    assert status == 0
    assert rows[0] == ["funder", "invoices", "invoiced", "collected", "rate_percent"]
    assert rows[1] == ["FUN-001", "1", "24.00", "0.00", "0.00"]


def test_the_rate_can_be_read_month_by_month(capsys: pytest.CaptureFixture[str], desk: str) -> None:
    seed(capsys)
    a_completed_visit(capsys)
    number = an_issued_invoice(capsys)
    run(capsys, "invoice", "pay", number, "--amount", "12.00", "--on", "2026-04-01")

    rows = json_ok(
        capsys,
        "report",
        "collection-rate",
        "--from",
        "2026-03-01",
        "--to",
        "2026-03-31",
        "--by-month",
    )

    assert len(rows) == 1
    assert rows[0]["month"] == "2026-03"
    assert rows[0]["invoiced_cents"] == 2400
    assert rows[0]["rate_bp"] == 0


def test_the_monthly_rate_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)
    a_completed_visit(capsys)
    number = an_issued_invoice(capsys)
    run(capsys, "invoice", "pay", number, "--amount", "12.00", "--on", "2026-04-01")

    status, out, _ = run(
        capsys,
        "report",
        "collection-rate",
        "--from",
        "2026-03-01",
        "--to",
        "2026-03-31",
        "--by-month",
        "--csv",
    )

    rows = [line.split(",") for line in out.strip().splitlines()]
    assert status == 0
    assert rows[0] == ["funder", "invoices", "invoiced", "collected", "rate_percent"]
    assert rows[1] == ["2026-03", "1", "24.00", "0.00", "0.00"]


def test_the_interest_can_be_read_by_the_month_it_was_due(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)
    a_completed_visit(capsys)
    an_issued_invoice(capsys)

    rows = json_ok(
        capsys, "report", "interest", "--as-of", "2026-06-30", "--rate", "8", "--by-month"
    )

    assert [row["month"] for row in rows] == ["2026-04"]
    assert rows[0]["amount_cents"] > 0


def test_the_interest_months_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)
    a_completed_visit(capsys)
    an_issued_invoice(capsys)

    status, out, _ = run(
        capsys, "report", "interest", "--as-of", "2026-06-30", "--rate", "8", "--by-month", "--csv"
    )

    rows = [line.split(",") for line in out.strip().splitlines()]
    assert status == 0
    assert rows[0] == ["month", "lines", "amount"]
    assert rows[1][0] == "2026-04"


# Bad debt: what could still fail to arrive, against the billing it came from.


def test_the_exposure_adds_the_three_kinds_of_trouble(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)
    a_completed_visit(capsys)
    number = an_issued_invoice(capsys)
    run(
        capsys,
        "invoice",
        "write-off",
        number,
        "--amount",
        "4.00",
        "--reason",
        "not pursued",
        "--on",
        "2026-03-20",
    )

    report = json_ok(
        capsys,
        "report",
        "bad-debt",
        "--from",
        "2026-03-01",
        "--to",
        "2026-03-31",
        "--as-of",
        "2026-06-30",
    )

    assert report["billed_cents"] == 2400
    assert report["written_off_cents"] == 400
    assert report["exposure_cents"] == (
        report["written_off_cents"] + report["disputed_cents"] + report["overdue_cents"]
    )
    assert report["share_bp"] > 0


def test_nothing_owed_is_no_exposure(database: Database) -> None:
    exposure = money_figures.bad_debt(
        database, start=date(2026, 3, 1), end=date(2026, 3, 31), as_of=date(2026, 6, 30)
    )

    assert exposure.exposure_cents == 0
    assert exposure.share_bp == 0


def test_the_exposure_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)
    a_completed_visit(capsys)
    an_issued_invoice(capsys)

    status, out, _ = run(
        capsys,
        "report",
        "bad-debt",
        "--from",
        "2026-03-01",
        "--to",
        "2026-03-31",
        "--as-of",
        "2026-06-30",
        "--csv",
    )

    rows = [line.split(",") for line in out.strip().splitlines()]
    assert status == 0
    assert rows[0] == ["line", "amount"]
    assert rows[1] == ["billed", "24.00"]
    assert [row[0] for row in rows[1:]] == [
        "billed",
        "written_off",
        "disputed",
        "overdue",
        "exposure",
        "share_percent",
    ]


def test_the_exposure_can_be_split_per_funder(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)
    a_completed_visit(capsys)
    number = an_issued_invoice(capsys)
    run(
        capsys,
        "invoice",
        "write-off",
        number,
        "--amount",
        "4.00",
        "--reason",
        "not pursued",
        "--on",
        "2026-03-20",
    )

    rows = json_ok(
        capsys,
        "report",
        "bad-debt",
        "--from",
        "2026-03-01",
        "--to",
        "2026-03-31",
        "--as-of",
        "2026-06-30",
        "--by-funder",
    )

    assert len(rows) == 1
    assert rows[0]["funder"] == "FUN-001"
    assert rows[0]["written_off_cents"] == 400
    assert rows[0]["exposure_cents"] == (
        rows[0]["written_off_cents"] + rows[0]["disputed_cents"] + rows[0]["overdue_cents"]
    )


def test_the_funder_exposure_adds_up_to_the_total(database: Database, issued: str) -> None:
    total = money_figures.bad_debt(
        database, start=date(2026, 3, 1), end=date(2026, 3, 31), as_of=date(2026, 12, 31)
    )
    funders = money_figures.exposure_by_funder(
        database, start=date(2026, 3, 1), end=date(2026, 3, 31), as_of=date(2026, 12, 31)
    )

    assert sum(row.exposure_cents for row in funders) == total.exposure_cents
