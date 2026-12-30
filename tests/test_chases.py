"""Which late invoices have gone quiet, and which were chased recently enough.

The report exists to catch the invoice nobody is arguing about and nobody is
chasing, so the tests are about the two ways that goes wrong: counting an invoice
that was chased last week, and losing an invoice that was never chased at all.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import billing, collection_reports, payments, reminders
from rotessa.errors import InputError
from rotessa.specs.enums import PaymentMethod, ReminderChannel
from rotessa.store.database import Database
from tests.cli_harness import a_completed_visit, an_issued_invoice, json_ok, run, seed
from tests.factories import a_visit

CLOCK = FrozenClock(datetime(2026, 4, 20, 18, 0, tzinfo=timezone.utc))
MONDAY = date(2026, 3, 2)


@pytest.fixture
def issued(database: Database, seeded: None) -> str:
    """One issued invoice for an hour of care, due on 2026-03-23."""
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


def test_an_invoice_never_chased_is_reported_without_a_date(
    database: Database, issued: str
) -> None:
    rows = collection_reports.chases_due(database, as_of=date(2026, 4, 20))

    assert [row.invoice_number for row in rows] == [issued]
    assert rows[0].last_chased_on is None
    assert rows[0].days_since_chase is None


def test_a_recent_chase_takes_the_invoice_off_the_list(database: Database, issued: str) -> None:
    reminders.remind(
        database,
        CLOCK,
        number=issued,
        channel=ReminderChannel.EMAIL,
        note="chased",
        actor="billing",
        sent_on=date(2026, 4, 10),
    )

    assert collection_reports.chases_due(database, as_of=date(2026, 4, 20)) == []


def test_a_chase_older_than_the_window_puts_it_back(database: Database, issued: str) -> None:
    reminders.remind(
        database,
        CLOCK,
        number=issued,
        channel=ReminderChannel.EMAIL,
        note="chased",
        actor="billing",
        sent_on=date(2026, 3, 25),
    )

    rows = collection_reports.chases_due(database, as_of=date(2026, 4, 20), quiet_days=14)

    assert rows[0].last_chased_on == date(2026, 3, 25)
    assert rows[0].days_since_chase == 26


def test_an_invoice_that_is_not_late_is_not_on_the_list(database: Database, issued: str) -> None:
    assert collection_reports.chases_due(database, as_of=date(2026, 3, 10)) == []


def test_a_paid_invoice_leaves_the_list(database: Database, issued: str) -> None:
    payments.record_payment(
        database,
        CLOCK,
        number=issued,
        amount_cents=2400,
        received_on=date(2026, 4, 1),
        method=PaymentMethod.BANK_TRANSFER,
        actor="billing",
    )

    assert collection_reports.chases_due(database, as_of=date(2026, 4, 20)) == []


@pytest.mark.parametrize("quiet", [0, -3])
def test_a_quiet_window_below_one_day_is_refused(database: Database, quiet: int) -> None:
    with pytest.raises(InputError):
        collection_reports.chases_due(database, as_of=date(2026, 4, 20), quiet_days=quiet)


def test_the_command_lists_the_invoice(capsys: pytest.CaptureFixture[str], desk: str) -> None:
    seed(capsys)
    a_completed_visit(capsys)
    number = an_issued_invoice(capsys)

    rows = json_ok(capsys, "report", "chases", "--as-of", "2026-04-20")

    assert [row["invoice"] for row in rows] == [number]
    assert rows[0]["last_chased_on"] is None


def test_the_reports_can_be_narrowed_to_one_funder(database: Database, issued: str) -> None:
    assert collection_reports.chases_due(
        database, as_of=date(2026, 4, 20), funder_reference="fun-001"
    )
    assert (
        collection_reports.chases_due(database, as_of=date(2026, 4, 20), funder_reference="FUN-999")
        == []
    )


def test_the_chases_can_be_added_up_per_funder(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)
    a_completed_visit(capsys)
    an_issued_invoice(capsys)

    rows = json_ok(capsys, "report", "chases", "--as-of", "2026-04-30", "--by-funder")

    assert len(rows) == 1
    assert rows[0]["funder"] == "FUN-001"
    assert rows[0]["lines"] == 1
    assert rows[0]["amount_cents"] > 0


def test_the_chase_totals_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)
    a_completed_visit(capsys)
    an_issued_invoice(capsys)

    status, out, _ = run(
        capsys, "report", "chases", "--as-of", "2026-04-30", "--by-funder", "--csv"
    )

    rows = [line.split(",") for line in out.strip().splitlines()]
    assert status == 0
    assert rows[0] == ["funder", "invoices", "amount"]
    assert rows[1][0] == "FUN-001"
    assert all(len(row) == 3 for row in rows)


def test_the_chases_can_be_grouped_by_the_month_they_fell_due(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)
    a_completed_visit(capsys)
    an_issued_invoice(capsys)

    rows = json_ok(capsys, "report", "chases", "--as-of", "2026-04-30", "--by-month")

    assert [row["month"] for row in rows] == ["2026-04"]
    assert rows[0]["amount_cents"] > 0


def test_the_chase_months_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)
    a_completed_visit(capsys)
    an_issued_invoice(capsys)

    status, out, _ = run(capsys, "report", "chases", "--as-of", "2026-04-30", "--by-month", "--csv")

    rows = [line.split(",") for line in out.strip().splitlines()]
    assert status == 0
    assert rows[0] == ["month", "lines", "amount"]
    assert rows[1][0] == "2026-04"
