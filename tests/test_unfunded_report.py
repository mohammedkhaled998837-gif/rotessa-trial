"""The unfunded minutes, split by funder.

A total says care was given away; a per-funder figure says whose cap is too low,
which is the conversation that changes the cap.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import billing, money_groups, money_reports, money_views, payments
from rotessa.errors import InputError
from rotessa.store.database import Database
from tests.cli_harness import a_completed_visit, an_issued_invoice, json_ok, run, seed
from tests.factories import a_visit

CLOCK = FrozenClock(datetime(2026, 4, 20, 18, 0, tzinfo=timezone.utc))
MONDAY = date(2026, 3, 2)
SEED_CAP = 30


@pytest.fixture
def invoice_number(database: Database, seeded: None) -> str:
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


def test_unfunded_minutes_are_reported_against_the_funder(
    database: Database, invoice_number: str
) -> None:
    rows = money_reports.unfunded_by_funder(database, start=MONDAY, end=MONDAY + timedelta(days=6))

    assert [(row.funder_reference, row.minutes, row.invoices) for row in rows] == [
        ("FUN-001", 30, 1)
    ]
    assert (
        money_reports.unfunded_minutes(database, start=MONDAY, end=MONDAY + timedelta(days=6)) == 30
    )


def test_a_voided_invoice_contributes_nothing(database: Database, invoice_number: str) -> None:
    from rotessa.domain import payments

    payments.void_invoice(database, CLOCK, number=invoice_number, actor="billing", reason="wrong")

    # The week keeps 60 delivered less 30 funded. The April withdrawal reverses 30.
    week = money_reports.unfunded_by_funder(database, start=MONDAY, end=MONDAY + timedelta(days=6))
    void = money_reports.unfunded_by_funder(database, start=CLOCK.today(), end=CLOCK.today())
    assert [(row.funder_reference, row.minutes) for row in week] == [("FUN-001", 30)]
    assert [(row.funder_reference, row.minutes) for row in void] == [("FUN-001", -30)]
    assert sum(row.minutes for row in week + void) == 0


def test_the_command_line_reports_it_and_exits_one(
    database: Database, invoice_number: str, monkeypatch: pytest.MonkeyPatch, capsys
) -> None:
    import json

    from rotessa.cli.main import main

    monkeypatch.setenv("ROTESSA_DB", str(database.path))
    monkeypatch.setenv("ROTESSA_ACTOR", "coordinator")

    status = main(["report", "unfunded", "--from", "2026-03-02", "--to", "2026-03-08", "--json"])
    body = capsys.readouterr().out

    assert status == 1
    assert json.loads(body)[0]["minutes"] == 30


# The same minutes split by client, which is the plan that needs changing.


def test_the_unfunded_minutes_are_reported_against_the_client(
    database: Database, invoice_number: str
) -> None:
    rows = money_groups.unfunded_by_client(database, start=MONDAY, end=MONDAY + timedelta(days=6))

    assert [(row.client_reference, row.minutes, row.invoices) for row in rows] == [
        ("CLI-0001", 30, 1)
    ]


def test_the_client_and_funder_views_add_up_to_the_same_minutes(
    database: Database, invoice_number: str
) -> None:
    by_funder = money_reports.unfunded_by_funder(
        database, start=MONDAY, end=MONDAY + timedelta(days=6)
    )
    by_client = money_groups.unfunded_by_client(
        database, start=MONDAY, end=MONDAY + timedelta(days=6)
    )

    assert sum(row.minutes for row in by_funder) == sum(row.minutes for row in by_client)


def test_a_void_invoice_is_not_unfunded_care(database: Database, invoice_number: str) -> None:
    payments.void_invoice(database, CLOCK, number=invoice_number, actor="billing", reason="wrong")

    rows = money_groups.unfunded_by_client(database, start=MONDAY, end=MONDAY + timedelta(days=6))

    assert [(row.client_reference, row.minutes) for row in rows] == [("CLI-0001", 30)]
    void = money_groups.unfunded_by_client(database, start=CLOCK.today(), end=CLOCK.today())
    assert [(row.client_reference, row.minutes) for row in void] == [("CLI-0001", -30)]
    assert sum(row.minutes for row in rows + void) == 0


def test_a_backwards_window_is_refused(database: Database, invoice_number: str) -> None:
    with pytest.raises(InputError):
        money_groups.unfunded_by_client(database, start=MONDAY, end=MONDAY - timedelta(days=1))


def test_the_command_reports_the_clients(capsys: pytest.CaptureFixture[str], desk: str) -> None:
    seed(capsys)
    a_completed_visit(capsys)
    an_issued_invoice(capsys)

    rows = json_ok(
        capsys, "report", "unfunded", "--from", "2026-03-01", "--to", "2026-03-31", "--by-client"
    )

    assert rows == []


def test_the_client_totals_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)
    a_completed_visit(capsys)
    an_issued_invoice(capsys)

    status, out, _ = run(
        capsys,
        "report",
        "unfunded",
        "--from",
        "2026-03-01",
        "--to",
        "2026-03-31",
        "--by-client",
        "--csv",
    )

    rows = [line.split(",") for line in out.strip().splitlines()]
    assert status == 0
    assert rows == [["client", "invoices", "minutes"]]


def test_the_unfunded_minutes_can_be_grouped_by_month(
    database: Database, invoice_number: str
) -> None:
    rows = money_views.unfunded_by_month(database, start=MONDAY, end=MONDAY + timedelta(days=6))

    assert [row.month_start for row in rows] == [date(2026, 3, 1)]
    assert rows[0].amount_cents == 30


def test_the_command_reports_the_months(capsys: pytest.CaptureFixture[str], desk: str) -> None:
    seed(capsys)
    a_completed_visit(capsys)
    an_issued_invoice(capsys)

    rows = json_ok(
        capsys, "report", "unfunded", "--from", "2026-03-01", "--to", "2026-03-31", "--by-month"
    )

    assert rows == []


def test_the_unfunded_months_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)
    a_completed_visit(capsys)
    an_issued_invoice(capsys)

    status, out, _ = run(
        capsys,
        "report",
        "unfunded",
        "--from",
        "2026-03-01",
        "--to",
        "2026-03-31",
        "--by-month",
        "--csv",
    )

    rows = [line.split(",") for line in out.strip().splitlines()]
    assert status == 0
    assert rows == [["month", "lines", "minutes"]]
