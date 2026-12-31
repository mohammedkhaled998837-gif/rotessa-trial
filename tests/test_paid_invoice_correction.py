"""Withdraw a paid claim without losing either side of the cash book."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from rotessa.money import parse_cents
from rotessa.store.database import Database
from tests.cli_harness import run
from tests.test_closed_period import DEC, JAN, Desk
from tests.test_correction_pay import DECEMBER, FEBRUARY, correct, paid_lines, work


@pytest.fixture
def book(desk: str, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch) -> Desk:
    return Desk(capsys, monkeypatch)


def issue(book: Desk) -> str:
    claim = book.read("invoice", "build", "--funder", "FUN-001", *DECEMBER)
    book.read("invoice", "issue", claim["number"])
    return str(claim["number"])


def received(book: Desk, minutes: int, receipt: str) -> tuple[str, str]:
    visit = work(book, "2026-12-07", minutes)
    book.on("2027-01-02")
    number = issue(book)
    book.check_due(number, minutes * 40)
    assert book.read("pay", "run", *DECEMBER)[0]["amount_cents"] == minutes * 25
    book.on("2027-01-05")
    book.read("pay", "paid", *DECEMBER, "--reference", "BACS")
    book.on("2027-01-06")
    book.move("pay", number, receipt, "--reference", "first")
    book.on("2027-01-12")
    return visit, number


def closed(book: Desk) -> dict[str, Any]:
    snapshot = {
        name: book.report(name, DEC)
        for name in (
            "billing-hours",
            "client-billing",
            "cash",
            "cash-gap",
            "margin",
            "invoice-tax",
            "debt-movement",
            "collection-rate",
            "funder-collection",
            "carer-cost",
        )
    }
    snapshot["statement"] = book.statement(DEC)
    snapshot["ageing"] = book.read("report", "ageing", "--as-of", DEC[1])
    return snapshot


def check_route(book: Desk, visit: str, number: str, held: str) -> None:
    for action in (
        ("visit", "correct", visit, "--minutes", "55"),
        ("invoice", "void", number),
    ):
        status, _, message = run(book.capture, *action, "--reason", "signed sheet")
        assert status == 2
        steps = [
            f"invoice refund {number} --amount {held}",
            f"invoice void {number}",
            "visit correct",
            "invoice build",
            "invoice issue",
            "invoice pay",
        ]
        positions = [message.index(step) for step in steps]
        assert positions == sorted(positions)
        if action[0] == "visit":
            assert "paid on 2027-01-05" in message


@pytest.mark.parametrize(
    ("before", "after", "receipt", "rebook", "total", "due", "adjustment"),
    [
        (50, 60, "20.00", "20.00", 2400, 400, 250),
        (60, 50, "24.00", "20.00", 2000, 0, -250),
        (50, 60, "10.00", "10.00", 2400, 1400, 250),
    ],
    ids=["increase", "decrease", "partial"],
)
def test_paid_correction_reconciles_each_day(
    book: Desk,
    desk: str,
    before: int,
    after: int,
    receipt: str,
    rebook: str,
    total: int,
    due: int,
    adjustment: int,
) -> None:
    visit, old = received(book, before, receipt)
    original = closed(book)
    paid = paid_lines(desk)
    assert original["billing-hours"][0]["billed_minutes"] == before
    assert original["margin"][0]["margin_cents"] == before * 15
    assert original["statement"]["closing_cents"] == original["cash"]["net_cents"] == 0
    check_route(book, visit, old, receipt)
    book.move("refund", old, receipt)
    book.read("invoice", "void", old, "--reason", "signed sheet")
    book.check_due(old, 0)
    correct(book, visit, after)
    assert closed(book) == original
    new = issue(book)
    assert new != old
    book.check_due(new, total)
    book.move("pay", new, rebook, "--reference", "replacement")
    book.check_due(new, due)
    assert book.read("invoice", "show", new)["carried_cents"] == 0
    kept = total - due
    returned = parse_cents(receipt)
    account = book.statement(JAN)
    assert account["closing_cents"] == due
    assert sorted(
        (line["on"], line["kind"], line["amount_cents"], line["reference"])
        for line in account["lines"]
        if line["kind"] in ("payment", "refund")
    ) == [
        ("2027-01-06", "payment", -returned, old),
        ("2027-01-12", "payment", -kept, new),
        ("2027-01-12", "refund", returned, old),
    ]
    cash = book.report("cash", JAN, "--by-month")
    assert (cash["received_cents"], cash["refunded_cents"], cash["net_cents"]) == (
        returned + kept,
        returned,
        kept,
    )
    assert book.report("cash-gap", JAN)[0]["gap_cents"] == due
    assert book.report("collection-rate", JAN)[0]["collected_cents"] == kept
    assert book.report("collection-rate", JAN, "--by-month")[0]["collected_cents"] == kept
    assert book.report("funder-collection", JAN)[0]["collected_cents"] == kept
    assert book.report("invoice-tax", JAN)[0]["total_cents"] == total
    for name in (
        "payment-on-void-invoice",
        "refund-on-void-invoice",
        "payment-duplicate",
        "payment-over-invoice",
        "refund-exceeds-received",
        "refund-before-payment",
        "refund-before-issue",
        "payment-before-issue",
        "invoice-total-mismatch",
        "invoice-line-amount-mismatch",
        "rate-drift",
        "pay-line-rate-mismatch",
    ):
        assert book.report(name, JAN) == [], name
    book.on("2027-02-28")
    lines = book.read("pay", "run", *FEBRUARY)
    assert len(lines) == 1
    line = lines[0]
    assert (line["corrected_on"], line["visit_id"], line["rate_cents"]) == (
        "2027-01-12",
        visit,
        1500,
    )
    assert (line["minutes"], line["amount_cents"]) == (after - before, adjustment)
    assert paid_lines(desk) == paid
    assert closed(book) == original
    assert book.read("db", "check")["ok"]


def test_partial_refund_still_blocks_and_both_checks_find_a_real_imbalance(
    book: Desk,
    desk: str,
) -> None:
    visit, number = received(book, 50, "20.00")
    book.move("refund", number, "6.75")
    check_route(book, visit, number, "13.25")
    book.on("2027-02-01")
    book.move("refund", number, "13.25")
    book.read("invoice", "void", number, "--reason", "wrong minutes")
    feb = ("2027-02-01", "2027-02-28")
    for name in ("payment-on-void-invoice", "refund-on-void-invoice"):
        assert book.report(name, JAN) == []
        assert book.report(name, feb) == []
    # Simulate an imported withdrawal with a cent left on the old invoice.
    with Database.open(Path(desk)) as db:
        db.execute("UPDATE invoice_refunds SET amount_cents=1324 WHERE amount_cents=1325")
    assert book.report("payment-on-void-invoice", JAN)[0]["amount_cents"] == 2000
    assert book.report("refund-on-void-invoice", JAN)[0]["amount_cents"] == 675
    assert book.report("refund-on-void-invoice", feb)[0]["amount_cents"] == 1324


@pytest.mark.parametrize(
    ("kind", "amount", "carried"),
    [("credit", "4.00", 400), ("write-off", "4.00", 400), ("write-off", "10.00", 1000)],
)
def test_refund_leaves_existing_reductions_on_the_claim(
    book: Desk,
    kind: str,
    amount: str,
    carried: int,
) -> None:
    visit, old = received(book, 50, "10.00")
    book.move(kind, old, amount)
    book.move("refund", old, "10.00")
    book.read("invoice", "void", old, "--reason", "signed sheet")
    correct(book, visit, 60)
    new = issue(book)
    assert book.read("invoice", "show", new)["carried_cents"] == carried
    book.move("pay", new, "10.00", "--reference", "replacement")
    assert book.read("invoice", "show", new)["due_cents"] == 2400 - 1000 - carried
    assert book.statement(JAN)["closing_cents"] == 2400 - 1000 - carried


@pytest.mark.parametrize("kind", ["dispute", "plan"])
def test_dispute_and_schedule_belong_to_the_original_invoice(book: Desk, kind: str) -> None:
    visit, old = received(book, 50, "10.00")
    if kind == "dispute":
        book.move("dispute", old, "4.00")
        action, records = "invoice settle", "disputes"
    else:
        book.read("invoice", "plan", old, "--instalments", "2", "--first", "2027-01-15")
        action, records = "invoice plan-cancel", "instalments"
    book.refuse("invoice", "void", old, "--reason", "signed sheet", message=action)
    book.move("refund", old, "10.00")
    book.refuse("visit", "correct", visit, "--minutes", "60", "--reason", "sheet", message=action)
    book.read("invoice", "void", old, "--reason", "signed sheet")
    correct(book, visit, 60)
    new = issue(book)
    assert book.read("invoice", records, old)
    assert book.read("invoice", records, new) == []
    book.check_due(new, 2400)


def test_final_write_off_without_a_receipt_explains_why_it_cannot_be_voided(book: Desk) -> None:
    visit = work(book, "2026-12-07", 50)
    book.on("2027-01-02")
    number = issue(book)
    book.move("write-off", number, "20.00")
    book.refuse("invoice", "void", number, "--reason", "sheet", message="invoice write-offs")
    book.refuse(
        "visit",
        "correct",
        visit,
        "--minutes",
        "60",
        "--reason",
        "sheet",
        message="no command to reverse a final write-off",
    )
