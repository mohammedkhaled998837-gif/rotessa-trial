"""How long a period waits to be billed: the days, the funders, and the drafts.

The lag is only honest if the two dates are the right two, so the tests pin the period
end, the issue date, the draft that has no date yet, and the window that reads the issue
date rather than the period.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import billing, invoice_lag
from rotessa.errors import InputError
from rotessa.store.database import Database
from tests.cli_harness import a_completed_visit, json_ok, run, seed
from tests.factories import a_visit

CLOCK = FrozenClock(datetime(2026, 4, 20, 18, 0, tzinfo=timezone.utc))
MONDAY = date(2026, 3, 2)


@pytest.fixture
def a_draft(database: Database, seeded: None) -> str:
    """A draft invoice for March, built but not issued."""
    a_visit(database, CLOCK.now(), day_on=MONDAY, minutes=60)
    invoice = billing.build_invoice(
        database,
        CLOCK,
        funder_reference="FUN-001",
        period_start=MONDAY,
        period_end=date(2026, 3, 31),
        actor="billing",
    )
    return invoice.number


def test_the_lag_is_the_days_the_period_waited(database: Database, a_draft: str) -> None:
    billing.issue_invoice(
        database, CLOCK, number=a_draft, actor="billing", issued_on=date(2026, 4, 10)
    )

    lag = invoice_lag.invoice_lag(database, start=date(2026, 4, 1), end=date(2026, 4, 30))

    assert [(funder.funder_reference, funder.invoices) for funder in lag.funders] == [
        ("FUN-001", 1)
    ]
    assert lag.funders[0].days_total == 10
    assert lag.average_days == 10


def test_the_window_reads_the_issue_date_not_the_period(database: Database, a_draft: str) -> None:
    billing.issue_invoice(
        database, CLOCK, number=a_draft, actor="billing", issued_on=date(2026, 4, 10)
    )

    march = invoice_lag.invoice_lag(database, start=date(2026, 3, 1), end=date(2026, 3, 31))

    assert march.funders == ()


def test_a_draft_is_waiting_rather_than_late(database: Database, a_draft: str) -> None:
    lag = invoice_lag.invoice_lag(database, start=date(2026, 3, 1), end=date(2026, 3, 31))

    assert lag.funders == ()
    assert lag.drafts == 1


def test_the_slowest_invoice_is_kept_beside_the_average(database: Database, a_draft: str) -> None:
    billing.issue_invoice(
        database, CLOCK, number=a_draft, actor="billing", issued_on=date(2026, 4, 10)
    )

    lag = invoice_lag.invoice_lag(database, start=date(2026, 4, 1), end=date(2026, 4, 30))

    assert lag.slowest_days == 10


def test_a_backwards_window_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        invoice_lag.invoice_lag(database, start=date(2026, 4, 1), end=date(2026, 3, 1))


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)
    a_completed_visit(capsys)
    assert (
        run(
            capsys,
            "invoice",
            "build",
            "--funder",
            "FUN-001",
            "--from",
            "2026-03-01",
            "--to",
            "2026-03-31",
        )[0]
        == 0
    )
    assert run(capsys, "invoice", "issue", "INV-2026-00001", "--on", "2026-03-09")[0] == 0

    payload = json_ok(capsys, "report", "invoice-lag", "--from", "2026-03-01", "--to", "2026-03-31")

    assert payload["funders"][0]["funder"] == "FUN-001"
    # The invoice was issued on the ninth of a period that ends on the thirty-first,
    # so it went out three weeks before the month it covers had finished.
    assert payload["funders"][0]["average_days"] == -22


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)
    a_completed_visit(capsys)
    assert (
        run(
            capsys,
            "invoice",
            "build",
            "--funder",
            "FUN-001",
            "--from",
            "2026-03-01",
            "--to",
            "2026-03-31",
        )[0]
        == 0
    )
    assert run(capsys, "invoice", "issue", "INV-2026-00001", "--on", "2026-03-09")[0] == 0

    status, out, _ = run(
        capsys, "report", "invoice-lag", "--from", "2026-03-01", "--to", "2026-03-31", "--csv"
    )

    assert status == 0
    assert out.splitlines()[0] == "funder,invoices,average_days,slowest_days"
    assert out.splitlines()[1].startswith("FUN-001,1,")
