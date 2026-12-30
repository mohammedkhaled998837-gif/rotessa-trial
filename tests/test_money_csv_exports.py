"""The money reports as files: one header, one row per line, nothing invented.

Each of these reports can be handed to a spreadsheet, so the tests hold the
column names still and hold the width of every row to them. A file whose rows
drift by a column is worse than no file at all: it opens, and it is wrong.
"""

from __future__ import annotations

import pytest

from tests.cli_harness import a_completed_visit, an_issued_invoice, run, seed


def a_month_of_money(capsys: pytest.CaptureFixture[str]) -> None:
    """A seeded desk with one issued invoice, which most of these reports need."""
    seed(capsys)
    a_completed_visit(capsys)
    an_issued_invoice(capsys)


def table(out: str) -> list[list[str]]:
    return [line.split(",") for line in out.strip().splitlines()]


def test_the_cash_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    a_month_of_money(capsys)

    status, out, _ = run(
        capsys, "report", "cash", "--from", "2026-03-01", "--to", "2026-03-31", "--csv"
    )

    rows = table(out)
    assert status == 0
    assert rows[0] == ["week_of", "invoiced", "received", "refunded", "net"]
    assert all(len(row) == 5 for row in rows)


def test_the_cash_file_holds_the_invoice_in_the_week_it_was_issued(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    a_month_of_money(capsys)

    _, out, _ = run(capsys, "report", "cash", "--from", "2026-03-01", "--to", "2026-03-31", "--csv")

    weeks = {row[0]: row for row in table(out)[1:]}
    invoiced = [row for row in weeks.values() if row[1] != "0.00"]
    assert len(invoiced) == 1
    assert invoiced[0][0].startswith("2026-03-")


def test_the_provision_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    a_month_of_money(capsys)

    status, out, _ = run(capsys, "report", "provision", "--as-of", "2026-04-30", "--csv")

    rows = table(out)
    assert status == 0
    assert rows[0] == ["band", "owed", "rate_bp", "provision"]
    assert all(len(row) == 4 for row in rows)


def test_the_chases_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    a_month_of_money(capsys)

    status, out, _ = run(capsys, "report", "chases", "--as-of", "2026-04-30", "--csv")

    rows = table(out)
    assert status in (0, 1)
    assert rows[0] == [
        "invoice",
        "funder",
        "due_on",
        "owed",
        "last_chased",
        "days_since_chase",
    ]
    assert all(len(row) == 6 for row in rows)


def test_the_chases_file_names_the_invoice_that_is_overdue(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    a_month_of_money(capsys)

    _, out, _ = run(capsys, "report", "chases", "--as-of", "2026-04-30", "--csv")

    rows = table(out)[1:]
    assert len(rows) == 1
    assert rows[0][0].startswith("INV-")
    assert rows[0][1] == "FUN-001"
    assert rows[0][4] == ""


def test_the_dso_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    a_month_of_money(capsys)

    status, out, _ = run(
        capsys, "report", "dso", "--from", "2026-03-01", "--to", "2026-04-30", "--csv"
    )

    rows = table(out)
    assert status == 0
    assert rows[0] == ["funder", "invoices", "average_days", "slowest_days"]
    assert all(len(row) == 4 for row in rows)


def test_the_write_offs_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    a_month_of_money(capsys)

    status, out, _ = run(
        capsys, "report", "write-offs", "--from", "2026-03-01", "--to", "2026-03-31", "--csv"
    )

    rows = table(out)
    assert status == 0
    assert rows[0] == ["written_off_on", "invoice", "funder", "amount", "reason", "by"]
    assert all(len(row) == 6 for row in rows)


def test_the_refunds_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    a_month_of_money(capsys)

    status, out, _ = run(
        capsys, "report", "refunds", "--from", "2026-03-01", "--to", "2026-03-31", "--csv"
    )

    rows = table(out)
    assert status == 0
    assert rows[0] == ["refunded_on", "invoice", "funder", "amount", "reason", "by"]
    assert all(len(row) == 6 for row in rows)


def test_the_instalments_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    a_month_of_money(capsys)

    status, out, _ = run(capsys, "report", "instalments", "--as-of", "2026-04-30", "--csv")

    rows = table(out)
    assert status == 0
    assert rows[0] == ["invoice", "funder", "part", "due_on", "amount", "days_overdue"]
    assert all(len(row) == 6 for row in rows)


def test_the_interest_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    a_month_of_money(capsys)

    status, out, _ = run(
        capsys, "report", "interest", "--as-of", "2026-04-30", "--rate", "8", "--csv"
    )

    rows = table(out)
    assert status == 0
    assert rows[0] == ["invoice", "funder", "due_on", "days_late", "owed", "interest"]
    assert all(len(row) == 6 for row in rows)


def test_the_disputes_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    a_month_of_money(capsys)

    status, out, _ = run(capsys, "report", "disputes", "--as-of", "2026-04-30", "--csv")

    rows = table(out)
    assert status == 0
    assert rows[0] == ["invoice", "funder", "amount", "opened_on", "days_open", "reason"]
    assert all(len(row) == 6 for row in rows)


def test_the_unfunded_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    a_month_of_money(capsys)

    status, out, _ = run(
        capsys, "report", "unfunded", "--from", "2026-03-01", "--to", "2026-03-31", "--csv"
    )

    rows = table(out)
    assert status == 0
    assert rows[0] == ["funder", "minutes", "invoices"]
    assert all(len(row) == 3 for row in rows)
