"""Sales tax is no part of a margin, and a share compares two amounts of the same kind.

By hand: 7 December has 11 delivered hours at 16.00, of which the council funds 10. The bill is
160.00, plus 14% tax of 22.40, less 10% retention of 16.00: 166.40 to pay. On 6 January the bill
is withdrawn and issued again, and 57.00 is credited, which is 50.00 and 7.00 of tax. December
earned 160.00, January gave back 50.00, and both months together are 110.00.
"""

from __future__ import annotations

from typing import Any

import pytest

from tests.cli_harness import run
from tests.test_closed_period import DEC, JAN, Desk

BOTH = (DEC[0], JAN[1])
CARE = "2026-12-07"


@pytest.fixture
def book(desk: str, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch) -> Desk:
    book = Desk(capsys, monkeypatch)
    book.on(CARE)
    book.read("funder", "rate", "FUN-001", "--from", DEC[0], "--rate", "16.00")
    book.read("funder", "cap", "FUN-001", "--from", DEC[0], "--funded-minutes", "600")
    book.read("funder", "retention", "FUN-001", "--from", DEC[0], "--percent", "10")
    book.read("settings", "set", "tax.default_bp", "1400")
    visit = book.visit(CARE)
    book.read("visit", "start", visit)
    book.read("visit", "complete", visit, "--minutes", "660", "--allow-long")
    book.on(DEC[1])
    first = _issue(book)
    assert (first["subtotal_cents"], first["tax_cents"], first["total_cents"]) == (
        16000,
        2240,
        16640,
    )
    book.read("pay", "run", "--from", DEC[0], "--to", DEC[1])
    book.on("2027-01-06")
    book.read("invoice", "void", first["number"], "--reason", "wrong wording")
    second = _issue(book)
    assert second["total_cents"] == 16640
    book.move("credit", second["number"], "57.00")
    return book


def _issue(book: Desk) -> dict[str, Any]:
    draft = book.read("invoice", "build", "--funder", "FUN-001", "--from", DEC[0], "--to", DEC[1])
    return dict(book.read("invoice", "issue", draft["number"]))


def _sum(rows: list[dict[str, Any]], name: str) -> int:
    return sum(int(row[name]) for row in rows)


@pytest.mark.parametrize(("window", "net"), [(DEC, 16000), (JAN, -5000), (BOTH, 11000)])
def test_every_margin_report_has_the_same_money_without_tax(
    book: Desk, window: tuple[str, str], net: int
) -> None:
    client = book.report("client-margin", window)
    assert _sum(client, "billed_cents") == net
    left = _sum(client, "margin_cents")
    for name in ("client-margin-trend", "funder-margin", "funder-margin-trend"):
        rows = book.report(name, window)
        assert (_sum(rows, "billed_cents"), _sum(rows, "margin_cents")) == (net, left), name
    for name in ("margin", "margin-per-hour"):
        rows = book.report(name, window)
        assert (_sum(rows, "revenue_cents"), _sum(rows, "margin_cents")) == (net, left), name


def test_a_contract_hour_never_shows_more_than_its_rate(book: Desk) -> None:
    (row,) = book.report("funder-hour-margin", DEC)
    # 160.00 over 11 delivered hours, the unpaid one included.
    assert row["billed_per_hour_cents"] == 1454


def test_shares_compare_the_same_kind_of_amount(book: Desk) -> None:
    assert book.report("concentration", BOTH)["billed_cents"] == 11000
    (held,) = book.report("retention-share", DEC)
    assert (held["retained_cents"], held["billed_cents"], held["share_bp"]) == (1600, 16000, 1000)
    # A credit is given with its tax, so the billing beside it has its tax too.
    (credited,) = book.report("credit-share", BOTH)
    assert (credited["credited_cents"], credited["billed_cents"]) == (5700, 16640)


@pytest.mark.parametrize("name", ["credit-share", "credit-trend", "dispute-share", "billing-lag"])
def test_a_column_with_tax_says_so(
    book: Desk, capsys: pytest.CaptureFixture[str], name: str
) -> None:
    _, output, _ = run(capsys, "report", name, "--from", BOTH[0], "--to", BOTH[1])
    assert "Billed with tax" in output


@pytest.mark.parametrize("name", ["carer-margin", "task-margin", "visit-value"])
def test_a_report_that_values_all_care_names_the_unpaid_hours(
    book: Desk, capsys: pytest.CaptureFixture[str], name: str
) -> None:
    _, output, _ = run(capsys, "report", name, "--from", DEC[0], "--to", DEC[1])
    assert "is valued at the contract rate: 1:00 hours are above" in output
    _, output, _ = run(capsys, "report", name, "--from", JAN[0], "--to", JAN[1])
    assert "no hours are above the funded hours" in output
