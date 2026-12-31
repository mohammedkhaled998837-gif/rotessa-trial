"""Reconcile dated transactions through the public commands on isolated desks."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from rotessa.store import audit, migrations
from rotessa.store.database import Database
from tests.cli_harness import run, seed

MARCH = ("2026-03-01", "2026-03-31")
APRIL = ("2026-04-01", "2026-04-30")
DEC = ("2026-12-01", "2026-12-31")
JAN = ("2027-01-01", "2027-01-31")
FEB = ("2027-02-01", "2027-02-28")


class Desk:
    def __init__(self, capture: pytest.CaptureFixture[str], env: pytest.MonkeyPatch):
        self.capture = capture
        self.env = env
        self.on("2026-03-02")
        seed(capture)

    def on(self, day: str) -> None:
        self.env.setenv("ROTESSA_NOW", day + "T10:00:00Z")

    def read(self, *args: str, status: int = 0) -> Any:
        code, output, error = run(self.capture, *args, "--json")
        assert code == status, (args, output, error)
        return json.loads(output)

    def refuse(self, *args: str, message: str) -> None:
        code, _, error = run(self.capture, *args)
        assert code != 0 and message in error, (args, code, error)

    def visit(self, day: str, client: str = "CLI-0001") -> str:
        self.read("rota", "generate", client, "--from", day, "--to", day)
        self.read("rota", "cover", "--from", day, "--to", day)
        return str(self.read("visit", "day", "--on", day)[0]["id"])

    def bill(
        self,
        day: str,
        amount: str,
        *,
        funder: str = "FUN-001",
        client: str = "CLI-0001",
        tax: str = "0",
    ) -> str:
        # Each fixture buys one hour, so the case amount is the price of that hour.
        self.on(day)
        self.read("funder", "rate", funder, "--from", day, "--rate", amount)
        visit = self.visit(day, client)
        self.read("visit", "start", visit)
        self.read("visit", "complete", visit, "--minutes", "60")
        return self.issue(day, funder, tax)

    def issue(self, day: str, funder: str = "FUN-001", tax: str = "0") -> str:
        draft = self.read(
            "invoice", "build", "--from", day, "--to", day, "--funder", funder, "--tax-bp", tax
        )
        self.read("invoice", "issue", draft["number"])
        return str(draft["number"])

    def move(self, kind: str, number: str, amount: str, *args: str) -> Any:
        flags = [] if kind == "pay" else ["--reason", "correction"]
        return self.read("invoice", kind, number, "--amount", amount, *flags, *args)

    def report(self, name: str, window: tuple[str, str], *args: str) -> Any:
        return self.read("report", name, "--from", window[0], "--to", window[1], *args)

    def statement(self, window: tuple[str, str], funder: str = "FUN-001") -> Any:
        return self.read("funder", "statement", funder, "--from", window[0], "--to", window[1])

    def check_due(self, number: str, cents: int) -> None:
        assert self.read("invoice", "show", number)["due_cents"] == cents
        assert self.read("invoice", "history", number)[-1]["balance_cents"] == cents


@pytest.fixture
def book(desk: str, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch) -> Desk:
    return Desk(capsys, monkeypatch)


def test_01_returned_money_cannot_be_refunded_or_spent_twice(book: Desk) -> None:
    number = book.bill("2026-03-02", "24.00")
    book.refuse("invoice", "pay", number, "--amount", "39.00", message="larger")
    book.move("pay", number, "15.00")
    book.move("refund", number, "15.00")
    book.refuse(
        "invoice", "refund", number, "--amount", "15.00", "--reason", "again", message="no money"
    )
    book.check_due(number, 2400)
    second = book.bill("2026-03-09", "24.00")
    book.check_due(second, 2400)
    assert book.statement(MARCH)["closing_cents"] == 4800


def test_02_midnight_belongs_to_april_once(book: Desk) -> None:
    number = book.bill("2026-03-02", "24.00")
    book.env.setenv("ROTESSA_NOW", "2026-04-01T00:00:00Z")
    book.move("pay", number, "10.00")
    assert [book.statement(month)["paid_cents"] for month in (MARCH, APRIL)] == [0, 1000]
    for month, expected in ((MARCH, 0), (APRIL, 1000)):
        assert book.report("cash", month, "--by-month")["received_cents"] == expected
        assert book.report("collection-rate", month, "--by-month")[0]["collected_cents"] == expected
        assert (
            book.report("debt-movement", month, "--by-funder")[0]["balance_cents"]
            == 2400 - expected
        )
    partial = book.report("debt-movement", ("2026-04-02", "2026-04-03"))[0]
    assert (partial["opening_cents"], partial["received_cents"]) == (1400, 0)


def test_03_refuse_future_events_and_care_already_billed(book: Desk) -> None:
    number = book.bill("2026-03-02", "24.00")
    book.move("pay", number, "5.00")
    for kind in ("pay", "refund", "credit", "write-off"):
        reason = [] if kind == "pay" else ["--reason", "typo"]
        book.refuse(
            "invoice",
            kind,
            number,
            "--amount",
            "1.00",
            "--on",
            "2026-03-03",
            *reason,
            message="not happened" if kind == "pay" else "future",
        )
    book.refuse(
        "invoice",
        "dispute",
        number,
        "--amount",
        "1.00",
        "--reason",
        "check",
        "--on",
        "2026-03-03",
        message="future",
    )
    book.check_due(number, 1900)
    visit = book.visit("2026-03-09")
    book.refuse("visit", "start", visit, message="before the day")
    book.on("2026-03-09")
    book.read("visit", "start", visit)
    book.read("visit", "complete", visit)
    later = book.visit("2026-03-16")
    draft = book.read(
        "invoice", "build", "--funder", "FUN-001", "--from", "2026-03-09", "--to", "2026-03-16"
    )
    book.refuse("invoice", "issue", draft["number"], "--on", "2026-03-17", message="future")
    book.on("2026-03-16")
    book.read("invoice", "issue", draft["number"])
    book.read("visit", "start", later)
    book.refuse("visit", "complete", later, message="already invoiced")
    book.check_due(draft["number"], 2400)


def test_04_partial_receipts_and_one_return(book: Desk) -> None:
    number = book.bill("2026-03-02", "24.00")
    for kind, amount, due in (
        ("pay", "10.00", 1400),
        ("pay", "6.00", 800),
        ("refund", "6.00", 1400),
        ("pay", "14.00", 0),
    ):
        book.move(kind, number, amount)
        book.check_due(number, due)
        detail = book.read("invoice", "show", number)
        paid = sum(p["amount_cents"] for p in detail["payments"])
        assert paid - detail["refunded_cents"] == detail["net_paid_cents"] == 2400 - due
        assert book.statement(MARCH)["closing_cents"] == due
    assert book.report("dso", MARCH, "--by-month")[0]["invoices"] == 1
    assert (book.statement(MARCH)["paid_cents"], book.statement(MARCH)["refunded_cents"]) == (
        3000,
        600,
    )


def test_05_refund_and_write_off_stay_on_their_own_days(book: Desk) -> None:
    number = book.bill("2026-03-02", "24.00")
    book.move("pay", number, "24.00")
    march = book.statement(MARCH)
    book.on("2026-04-10")
    book.move("refund", number, "15.00")
    book.on("2026-04-11")
    book.move("write-off", number, "5.00")
    assert book.statement(MARCH) == march
    april = book.statement(APRIL)
    assert [line["amount_cents"] for line in april["lines"]] == [1500, -500]
    assert april["opening_cents"] == march["closing_cents"] == 0
    assert april["closing_cents"] == book.report("debt-movement", APRIL)[0]["closing_cents"] == 1000
    assert book.report("cash", APRIL, "--by-month")["net_cents"] == -1500
    book.check_due(number, 1000)
    detail = book.read("invoice", "show", number)
    assert (detail["written_off_cents"], detail["net_paid_cents"]) == (500, 900)


def _filtered_reports(book: Desk) -> dict[str, Any]:
    """All invoice reports that accept a funder, including their grouped forms."""
    results: dict[str, Any] = {}
    window = ("--from", "2026-03-01", "--to", "2026-04-30")
    as_of = ("--as-of", "2026-04-30")
    both = ("", "--by-funder", "--by-month")
    for name, flags, views in (
        ("debt-movement", window, both[:2]),
        ("dso", window, ("", "--by-month")),
        ("expected-cash", window, both),
        ("retention", window, both),
        ("dispute-outcomes", window, both[:2]),
        ("ageing", as_of, both[:2]),
        ("disputes", as_of, ("",)),
        ("provision", as_of, both[:2]),
        ("retention-ageing", as_of, both[:2]),
        ("dispute-ageing", as_of, both),
        ("interest", (*as_of, "--rate", "8"), both),
        ("chases", as_of, both),
    ):
        for view in views:
            args = ("report", name, *flags, "--funder", "FUN-001")
            code, out, error = run(book.capture, *args, *([view] if view else []), "--json")
            assert code in (0, 1) and out and not error, (name, view, error)
            assert "FUN-002" not in out
            results[name + view] = out
    results["invoices"] = book.read("invoice", "list", "--funder", "FUN-001")
    results["statement"] = book.statement((MARCH[0], APRIL[1]))
    return results


def test_06_each_filtered_report_is_unchanged_by_a_second_account(book: Desk) -> None:
    first = book.bill("2026-03-02", "24.00")
    before = _filtered_reports(book)
    book.read("funder", "add", "--name", "Bridge Trust", "--rate", "24.00")
    book.read("funder", "retention", "FUN-002", "--percent", "5")
    book.read("client", "add", "--name", "Other client", "--funder", "FUN-002")
    book.read("plan", "add", "CLI-0002", "--starts", "2026-03-02")
    book.read(
        "plan",
        "line",
        "CLI-0002",
        "--weekday",
        "mon",
        "--from",
        "09:00",
        "--to",
        "11:00",
        "--minutes",
        "60",
        "--task",
        "personal care",
        "--skill",
        "moving",
    )
    paid = book.bill("2026-03-09", "100.00", funder="FUN-002", client="CLI-0002")
    book.move("pay", paid, "95.00")
    other = book.bill("2026-03-16", "100.00", funder="FUN-002", client="CLI-0002")
    dispute = book.move("dispute", other, "10.00")
    book.read("invoice", "settle", dispute["dispute"]["id"], "--outcome", "rejected")
    book.move("dispute", other, "5.00")
    book.on("2026-04-30")
    assert book.statement((MARCH[0], APRIL[1]), "FUN-002")["closing_cents"] == 9500
    assert before["statement"]["closing_cents"] == 2400
    assert before["invoices"][0]["number"] == first
    assert _filtered_reports(book) == before


def test_07_cairo_short_and_long_days_and_restore(book: Desk, tmp_path: Path) -> None:
    number = book.bill("2026-03-02", "24.00")
    # Cairo skips 00:00 in April and sees 23:30 twice in October.
    for first, again in (
        ("2026-04-24T01:00:00+03:00", "2026-04-24T23:59:59+03:00"),
        ("2026-10-29T23:30:00+03:00", "2026-10-29T23:30:00+02:00"),
    ):
        book.env.setenv("ROTESSA_NOW", first)
        book.move("pay", number, "5.00", "--reference", "bank")
        book.env.setenv("ROTESSA_NOW", again)
        book.refuse(
            "invoice",
            "pay",
            number,
            "--amount",
            "5.00",
            "--reference",
            "bank",
            message="already recorded",
        )
    book.check_due(number, 1400)
    window = ("2026-01-01", "2026-12-31")
    original = book.statement(window)
    assert [line["on"] for line in original["lines"]] == ["2026-03-02", "2026-04-24", "2026-10-29"]
    ledger = book.report("debt-movement", window)
    backup = str(tmp_path / "copy.db")
    book.read("db", "backup", backup)
    book.env.setenv("ROTESSA_DB", str(tmp_path / "empty.db"))
    book.read("db", "restore", backup, "--force")
    assert book.read("db", "check")["ok"]
    assert book.statement(window) == original
    assert book.report("debt-movement", window) == ledger
    book.check_due(number, 1400)


def test_08_two_corrections_after_month_end(book: Desk) -> None:
    first = book.bill("2026-03-02", "1000.00")
    second = book.bill("2026-03-09", "500.00")
    march = book.statement(MARCH)
    book.on("2026-04-02")
    book.move("credit", first, "200.00")
    book.read("invoice", "void", second, "--reason", "duplicate")
    assert book.statement(MARCH) == march
    assert march["closing_cents"] == book.statement(APRIL)["opening_cents"] == 150000
    assert [line["amount_cents"] for line in book.statement(APRIL)["lines"]] == [-20000, -50000]
    assert book.statement(APRIL)["closing_cents"] == 80000
    window = (MARCH[0], APRIL[1])
    for name, key in (
        ("invoice-tax", "total_cents"),
        ("invoice-size", "billed_cents"),
        ("margin", "revenue_cents"),
        ("funder-rate-trend", "amount_cents"),
        ("client-billing-trend", "billed_cents"),
    ):
        assert [row[key] for row in book.report(name, window)] == [150000, -70000], name
    assert [
        row["invoiced_cents"] for row in book.report("cash", window, "--by-month")["months"]
    ] == [150000, -70000]
    assert [row["closing_cents"] for row in book.report("debt-movement", window)] == [150000, 80000]
    assert (
        book.read("report", "ageing", "--as-of", "2026-04-30", status=1)["overdue_cents"] == 80000
    )


def test_09_credit_does_not_restart_age_or_interest(book: Desk) -> None:
    number = book.bill("2026-03-02", "1000.00")
    book.on("2026-05-01")
    interest = ("report", "interest", "--rate", "8")
    before = book.read(*interest)[0]
    book.move("credit", number, "200.00")
    after = book.read(*interest)[0]
    assert before["due_on"] == after["due_on"] == "2026-04-01"
    assert before["days_late"] == after["days_late"] == 30
    # 8% for 30/365 of the year on 1000.00 and on 800.00.
    assert (before["interest_cents"], after["interest_cents"]) == (658, 526)
    assert book.read(*interest, "--as-of", "2026-04-30")[0]["due_cents"] == 100000


def test_09_only_the_increase_on_reissue_starts_again(book: Desk) -> None:
    # One hour at 1000.00, then a missing twelve minutes for the same funder.
    book.read("funder", "rate", "FUN-001", "--from", "2026-03-02", "--rate", "1000.00")
    first = book.visit("2026-03-02")
    book.read("visit", "start", first)
    book.read("visit", "complete", first)
    extra = book.visit("2026-03-09")
    book.on("2026-03-09")
    book.read("visit", "start", extra)
    build = (
        "invoice",
        "build",
        "--from",
        "2026-03-02",
        "--to",
        "2026-03-09",
        "--funder",
        "FUN-001",
    )
    number = book.read(*build)["number"]
    book.read("invoice", "issue", number)
    book.on("2026-05-08")
    book.read("invoice", "void", number, "--reason", "missing care")
    book.read("visit", "complete", extra, "--minutes", "12", "--allow-short")
    replacement = book.read(*build)["number"]
    book.read("invoice", "issue", replacement)
    book.check_due(replacement, 120000)
    rows = book.read("report", "interest", "--rate", "8")
    assert [(r["due_cents"], r["days_late"], r["interest_cents"]) for r in rows] == [
        (100000, 30, 658)
    ]
    rows = book.read("report", "invoice-overdue", "--as-of", "2026-06-08")
    assert [(r["due_on"], r["due_cents"]) for r in rows] == [
        ("2026-04-08", 100000),
        ("2026-06-07", 20000),
    ]
    totals = book.read("report", "ageing", "--by-funder", "--as-of", "2026-06-08", status=1)
    assert (totals[0]["invoices"], totals[0]["due_cents"]) == (1, 120000)


def test_10_overdue_until_an_outcome_is_entered(book: Desk) -> None:
    number = book.bill("2026-03-02", "24.00")
    book.on("2026-04-02")
    assert book.read("report", "invoice-overdue")[0]["days_late"] == 1
    book.read("db", "check")
    book.on("2026-04-03")
    assert book.read("report", "invoice-overdue")[0]["days_late"] == 2
    assert book.read("report", "chases")[0]["invoice"] == number
    book.move("pay", number, "24.00")
    assert book.read("report", "invoice-overdue") == []
    assert book.read("report", "invoice-overdue", "--as-of", "2026-04-02")[0]["due_cents"] == 2400


def _year_end(book: Desk) -> str:
    book.on("2026-11-30")
    book.read("funder", "rate", "FUN-001", "--from", "2026-11-30", "--rate", "160.00")
    visit = book.visit("2026-11-30")
    book.read("visit", "start", visit)
    book.read("visit", "complete", visit)
    book.on("2026-12-01")
    number = book.issue("2026-11-30")
    export = ("funder", "statement", "FUN-001", "--from", DEC[0], "--to", DEC[1], "--csv")
    status, csv, _ = run(book.capture, *export)
    assert status == 0 and "160.00" in csv
    sent = book.statement(DEC)
    assert sent["lines"][0]["on"] == "2026-12-01"
    assert sent["closing_cents"] == 16000
    book.on("2027-01-06")
    book.read("invoice", "void", number, "--reason", "correction")
    replacement = book.issue("2026-11-30")
    book.bill("2027-01-11", "310.00")
    assert book.statement(DEC) == sent
    assert run(book.capture, *export) == (0, csv, "")
    assert book.read("invoice", "show", number)["voided_on"] == "2027-01-06"
    return replacement


def test_11a_withdraw_and_reissue_in_january(book: Desk) -> None:
    _year_end(book)
    window = (DEC[0], JAN[1])
    jan = book.statement(JAN)
    assert (jan["opening_cents"], jan["voided_cents"], jan["invoiced_cents"]) == (
        16000,
        16000,
        47000,
    )
    assert [line["amount_cents"] for line in jan["lines"]] == [16000, -16000, 31000]
    assert jan["closing_cents"] == 47000
    assert book.report("cash", window, "--by-month")["invoiced_cents"] == 47000
    for name, key in (
        ("invoice-tax", "total_cents"),
        ("invoice-size", "billed_cents"),
        ("debt-movement", "invoiced_cents"),
    ):
        assert [row[key] for row in book.report(name, window)] == [16000, 31000], name
    # The first invoice covers November 30. In January the reversal and
    # replacement cancel each other and the new care adds 310.00.
    for name, key in (
        ("margin", "revenue_cents"),
        ("funder-rate-trend", "amount_cents"),
        ("client-billing-trend", "billed_cents"),
    ):
        rows = book.report(name, ("2026-11-01", JAN[1]))
        assert [(row["month"], row[key]) for row in rows] == [
            ("2026-11", 16000),
            ("2027-01", 31000),
        ], name
        assert book.report(name, DEC) == [], name
    assert book.report("billing-lag", JAN)[0]["billed_cents"] == 31000


def test_11b_credit_and_its_tax_are_february_money(book: Desk) -> None:
    number = book.bill("2027-01-04", "100.00", tax="2000")
    original = book.report("invoice-tax", JAN)
    book.on("2027-02-01")
    book.move("credit", number, "41.00")
    assert book.report("invoice-tax", JAN) == original
    assert (original[0]["total_cents"], original[0]["tax_cents"]) == (12000, 2000)
    # 4100 x 2000 / 12000 rounds to 683 cents of tax. 4100 - 683 = 3417.
    credit = book.report("invoice-tax", FEB)[0]
    assert (credit["total_cents"], credit["subtotal_cents"], credit["tax_cents"]) == (
        -4100,
        -3417,
        -683,
    )
    assert book.report("funder-rate-trend", FEB)[0]["amount_cents"] == -3417
    assert book.report("cash", FEB, "--by-month")["invoiced_cents"] == -4100
    assert book.statement(FEB)["closing_cents"] == 7900
    lag = book.report("billing-lag", FEB)[0]
    assert (lag["invoices"], lag["median_days"], lag["worst_days"], lag["billed_cents"]) == (
        0,
        None,
        None,
        -4100,
    )
    book.on("2027-03-01")
    book.move("credit", number, "79.00")
    assert book.report("invoice-tax", FEB)[0] == credit
    assert book.report("invoice-tax", ("2027-03-01", "2027-03-31"))[0]["tax_cents"] == -1317


def test_11c_quarter_year_and_statement_agree(book: Desk) -> None:
    replacement = _year_end(book)
    book.on("2027-02-01")
    book.move("credit", replacement, "41.00")
    for start, end, opening, change, closing in (
        ("2026-10-01", "2026-12-31", 0, 16000, 16000),
        ("2026-01-01", "2026-12-31", 0, 16000, 16000),
        ("2027-01-01", "2027-03-31", 16000, 26900, 42900),
        ("2027-01-01", "2027-12-31", 16000, 26900, 42900),
    ):
        window = (start, end)
        account = book.statement(window)
        assert (account["opening_cents"], account["closing_cents"]) == (opening, closing)
        months = book.report("debt-movement", window)
        assert (months[0]["opening_cents"], months[-1]["closing_cents"]) == (opening, closing)
        assert sum(row["total_cents"] for row in book.report("invoice-tax", window)) == change
        assert book.report("cash", window, "--by-month")["invoiced_cents"] == change


def test_11d_real_receipt_predates_the_correction(book: Desk) -> None:
    number = book.bill("2026-03-02", "160.00")
    book.on("2026-04-06")
    book.read("invoice", "void", number, "--reason", "wrong amount")
    replacement = book.issue("2026-03-02")
    book.on("2026-04-08")
    book.move("pay", number, "41.00", "--on", "2026-03-31")
    book.refuse("invoice", "pay", number, "--amount", "1.00", "--on", "2026-04-07", message="void")
    assert book.read("invoice", "show", number)["state"] == "void"
    assert book.statement(MARCH)["lines"][-1]["on"] == "2026-03-31"
    assert book.statement(MARCH)["closing_cents"] == 11900
    assert book.statement(APRIL)["closing_cents"] == 11900
    assert (
        book.read("report", "ageing", "--as-of", "2026-04-30", status=1)["overdue_cents"] == 11900
    )
    current = book.read("invoice", "show", replacement)
    assert (current["total_cents"], current["carried_cents"], current["due_cents"]) == (
        16000,
        4100,
        11900,
    )
    book.refuse("invoice", "pay", replacement, "--amount", "120.00", message="larger")
    assert book.report("payment-on-void-invoice", MARCH) == []
    assert book.report("cash", MARCH, "--by-month")["received_cents"] == 4100
    assert book.report("cash", APRIL, "--by-month")["received_cents"] == 0
    book.on("2026-05-01")
    book.move("pay", replacement, "119.00")
    assert book.statement(APRIL)["closing_cents"] == 11900
    may = ("2026-05-01", "2026-05-31")
    assert book.statement(may)["closing_cents"] == 0
    assert book.report("dso", may, "--by-month")[0]["invoices"] == 1


def test_v34_void_backfill_requires_the_matching_audit_event(
    desk: str, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    with monkeypatch.context() as old:
        old.setattr(migrations, "MIGRATIONS", migrations.MIGRATIONS[:34])
        book = Desk(capsys, monkeypatch)
    with Database.open(Path(desk)) as database, database.transaction():
        assert migrations.schema_version(database) == 34
        for number in ("known", "unknown"):
            database.execute(
                """INSERT INTO invoices
                   (id, number, funder_id, period_start, period_end, state, issued_on,
                    due_on, minutes_billed, subtotal_cents, tax_cents, total_cents,
                    created_at, updated_at)
                   SELECT ?, ?, id, '2026-11-30', '2026-11-30', 'void', '2026-12-01',
                          '2026-12-31', 60, 16000, 0, 16000,
                          '2026-12-01T00:00:00Z', '2027-03-01T00:00:00Z'
                   FROM funders WHERE reference = 'FUN-001'""",
                (number, number),
            )
        for entity, number, action in (
            ("invoice", "known", "invoice.void"),
            ("invoice", "unknown", "invoice.issue"),
            ("visit", "unknown", "invoice.void"),
        ):
            audit.record(
                database,
                ts="2027-01-06T00:00:00Z",
                actor="billing",
                action=action,
                entity=entity,
                entity_id=number,
                detail={},
            )
    book.on("2027-03-05")
    migration = book.read("db", "migrate")
    assert migration["applied"] == [35, 36, 37]
    assert migration["notices"] == ["unknown: day of void not recorded"]
    assert book.read("db", "migrate")["applied"] == []
    assert book.read("db", "check")["ok"]
    assert book.read("invoice", "show", "known")["voided_on"] == "2027-01-06"
    unknown = book.read("invoice", "show", "unknown")
    assert unknown["voided_on"] is None
    assert unknown["void_notice"] == "day of void not recorded"
    assert book.statement(DEC)["closing_cents"] == 32000
    account = book.statement(JAN)
    assert account["voided_cents"] == account["closing_cents"] == 16000
    assert account["notices"] == ["unknown: day of void not recorded"]
    status, csv, _ = run(
        capsys, "funder", "statement", "FUN-001", "--from", JAN[0], "--to", JAN[1], "--csv"
    )
    assert status == 0 and ",notice,,unknown: day of void not recorded,," in csv
    assert book.report("invoice-tax", JAN)[0]["total_cents"] == -16000


def test_backdated_receipt_before_credit_cannot_be_booked_twice(book: Desk) -> None:
    number = book.bill("2026-03-02", "100.00")
    book.on("2026-04-05")
    book.move("credit", number, "41.00")
    book.move("pay", number, "80.00", "--on", "2026-03-31")
    assert book.statement(MARCH)["closing_cents"] == 2000
    assert book.statement(APRIL)["closing_cents"] == -2100
    book.refuse(
        "invoice",
        "pay",
        number,
        "--amount",
        "80.00",
        "--on",
        "2026-03-31",
        message="already recorded",
    )
    book.refuse(
        "invoice", "pay", number, "--amount", "21.00", "--on", "2026-03-30", message="larger"
    )


def test_rounding_is_cumulative_even_for_a_single_month_query(book: Desk) -> None:
    number = book.bill("2026-03-02", "100.00", tax="2000")
    book.move("credit", number, "0.02")
    book.on("2026-04-01")
    book.move("credit", number, "0.02")
    # 2/6 rounds to zero cents, 4/6 rounds to one.
    assert book.report("invoice-tax", MARCH)[0]["tax_cents"] == 2000
    assert book.report("invoice-tax", APRIL)[0]["tax_cents"] == -1
    assert book.report("invoice-tax", APRIL)[0]["subtotal_cents"] == -1


def test_due_schedule_uses_the_balance_at_the_named_date(book: Desk) -> None:
    number = book.bill("2026-03-02", "24.00")
    book.read("invoice", "plan", number, "--instalments", "2", "--first", "2026-03-31")
    command = ("report", "instalments", "--as-of")
    before = book.read(*command, "2026-03-31")
    assert [row["amount_cents"] for row in before] == [1200]
    book.on("2026-04-05")
    book.move("pay", number, "24.00")
    assert book.read(*command, "2026-04-05") == []
    assert book.read(*command, "2026-03-31") == before


def test_later_dispute_resolution_preserves_the_hold_at_close(book: Desk) -> None:
    number = book.bill("2026-03-02", "24.00")
    book.on("2026-04-02")
    dispute = book.move("dispute", number, "5.00")["dispute"]["id"]
    before = book.statement(APRIL)
    book.refuse(
        "invoice",
        "settle",
        dispute,
        "--outcome",
        "rejected",
        "--on",
        "2026-04-03",
        message="future",
    )
    ageing = ("report", "ageing", "--as-of", "2026-04-30")
    assert book.read(*ageing, status=1)["overdue_cents"] == 1900
    book.on("2026-05-10")
    book.read("invoice", "settle", dispute, "--outcome", "accepted")
    assert book.statement(APRIL) == before
    assert book.read(*ageing, status=1)["overdue_cents"] == 1900
    assert len(book.read("report", "disputes", "--as-of", "2026-04-30", status=1)) == 1
    assert book.read("report", "disputes", "--as-of", "2026-05-10") == []
    assert book.statement(("2026-05-01", "2026-05-31"))["closing_cents"] == 1900


def test_pay_cost_and_cash_each_keep_their_own_month(book: Desk) -> None:
    book.bill("2026-03-02", "24.00")
    period = ("--from", MARCH[0], "--to", MARCH[1])
    book.on("2026-03-31")
    book.read("pay", "run", *period)
    march = book.report("margin", MARCH)
    assert march[0]["cost_cents"] == 1500
    book.on("2026-04-03")
    book.read("pay", "void", *period, "--reason", "check hours")
    assert book.report("margin", MARCH) == march
    assert book.report("margin", APRIL)[0]["cost_cents"] == -1500
    book.on("2026-05-01")
    book.read("pay", "run", *period)
    book.refuse("pay", "paid", *period, "--on", "2026-06-01", message="future")
    book.on("2026-06-01")
    book.read("pay", "paid", *period)
    window = (MARCH[0], "2026-06-30")
    for name, key in (("margin", "cost_cents"), ("pay-run-trend", "amount_cents")):
        assert [row[key] for row in book.report(name, window)] == [1500, -1500, 1500]
    hourly = book.report("pay-hour-trend", window)
    assert [r["amount_cents"] for r in hourly] == [1500, -1500, 1500, 0]
    assert [r["paid_cents"] for r in hourly] == [0, 0, 0, 1500]
    runs = book.report("pay-run-trend", window)
    assert [r["voided_cents"] for r in runs] == [0, 1500, 0]
    owed = ("report", "pay-run-owed", "--as-of")
    assert book.read(*owed, "2026-03-31")[0]["owed_cents"] == 1500
    assert book.read(*owed, "2026-04-30") == []
    assert book.read(*owed, "2026-05-31")[0]["owed_cents"] == 1500
    assert book.read(*owed, "2026-06-30") == []
    assert book.report("pay-voids", APRIL)[0]["amount_cents"] == 1500
    lag = book.report("pay-lag-trend", window)
    assert [r["unpaid_cents"] for r in lag] == [1500, -1500, 1500, -1500]
    assert [r["paid"] for r in lag] == [0, 0, 0, 1]


def test_overdue_visit_is_still_open_the_next_morning(book: Desk, desk: str) -> None:
    from datetime import datetime, timezone

    from rotessa.domain import visits

    visit_id = book.visit("2026-03-02")

    def late(day: int) -> list[str]:
        with Database.open(Path(desk)) as database:
            return [
                visit.id
                for visit in visits.overdue(
                    database, now=datetime(2026, 3, day, 9, tzinfo=timezone.utc), grace_minutes=0
                )
            ]

    assert late(3) == [visit_id]
    book.on("2026-03-04")
    assert book.read("db", "check")["ok"]
    assert late(4) == [visit_id]
    book.refuse("visit", "start", visit_id, message="scheduled day")
    book.read("visit", "miss", visit_id, "--reason", "no visit on Monday")
    assert late(5) == []


def test_care_and_statements_use_different_months_for_the_first_issue(book: Desk) -> None:
    visit = book.visit("2026-03-02")
    book.read("visit", "start", visit)
    book.read("visit", "complete", visit, "--minutes", "60")
    book.read("funder", "cap", "FUN-001", "--from", "2026-04-01", "--funded-minutes", "300")
    book.read(
        "visit", "correct", visit, "--minutes", "55", "--reason", "Signed sheet shows 55 minutes"
    )
    book.on("2026-04-01")
    period = ("--from", MARCH[0], "--to", MARCH[1])
    book.read("pay", "run", *period)
    draft = book.read("invoice", "build", "--funder", "FUN-001", *period)
    number = draft["number"]
    book.read("invoice", "issue", number)

    # 55 minutes at 24.00 and 15.00 give 22.00 billed, 13.75 pay and 8.25 margin.
    assert book.statement(MARCH)["closing_cents"] == 0
    assert book.statement(APRIL)["closing_cents"] == 2200
    assert book.report("invoice-tax", MARCH) == []
    assert book.report("invoice-tax", APRIL)[0]["total_cents"] == 2200
    assert book.report("unbilled-care", MARCH) == []
    assert book.report("rate-drift", MARCH) == []
    hours = book.report("billing-hours", (MARCH[0], APRIL[1]))
    assert [(r["delivered_minutes"], r["billed_minutes"]) for r in hours] == [(55, 55), (0, 0)]
    lag = book.report("billing-lag", MARCH)[0]
    assert (lag["billed_cents"], lag["invoices"], lag["median_days"]) == (2200, 1, 1)
    assert book.report("billing-lag", APRIL) == []
    for report in ("margin-per-hour", "client-hour-margin", "funder-hour-margin"):
        row = book.report(report, MARCH)[0]
        assert (row["margin_cents"], row["margin_per_hour_cents"]) == (825, 900), report

    amounts = {
        "margin": "revenue_cents",
        "margin-per-hour": "revenue_cents",
        "client-billing": "amount_cents",
        "client-billing-trend": "billed_cents",
        "client-concentration": "billed_cents",
        "client-rate-trend": "billed_cents",
        "funder-rate-trend": "amount_cents",
        "rate-ageing": "money_in_window_cents",
        "billing-lag": "billed_cents",
        "client-margin": "billed_cents",
        "client-margin-trend": "billed_cents",
        "client-hour-margin": "billed_cents",
        "funder-margin": "billed_cents",
        "funder-margin-trend": "billed_cents",
        "funder-hour-margin": "billed_cents",
    }
    before = {name: book.report(name, MARCH) for name in amounts}
    book.on("2026-04-02")
    book.move("credit", number, "6.00")
    assert book.statement(APRIL)["closing_cents"] == 1600
    for name, key in amounts.items():
        assert before[name][0][key] == 2200, name
        assert book.report(name, MARCH) == before[name], name
        assert book.report(name, APRIL)[0][key] == -600, name


def test_care_report_headings_are_only_in_human_output(book: Desk) -> None:
    for name in (
        "billing-hours",
        "billing-lag",
        "carer-margin",
        "client-billing",
        "client-billing-trend",
        "client-concentration",
        "client-hour-margin",
        "client-margin",
        "client-margin-trend",
        "client-rate-trend",
        "funder-hour-margin",
        "funder-margin",
        "funder-margin-trend",
        "funder-rate-trend",
        "margin",
        "margin-per-hour",
        "pay-per-delivered-hour",
        "rate-ageing",
        "rate-drift",
        "rate-gap",
        "task-margin",
        "unbilled-care",
        "unfunded",
        "unfunded-cost",
        "unfunded-share",
        "unit-cost",
        "visit-value",
    ):
        args = ("report", name, "--from", MARCH[0], "--to", MARCH[1])
        status, output, _ = run(book.capture, *args)
        assert status == 0 and "by month of care" in output.splitlines()[0], name
        with pytest.raises(SystemExit) as help_exit:
            run(book.capture, "report", name, "--help")
        assert help_exit.value.code == 0
        assert "by month of care" in " ".join(book.capture.readouterr().out.split()), name
        status, csv, _ = run(book.capture, *args, "--csv")
        assert status == 0 and "by month of care" not in csv, name


def test_coverage_keeps_the_care_month_after_a_withdrawal(book: Desk) -> None:
    book.read("funder", "cap", "FUN-001", "--from", MARCH[0], "--minutes", "30")
    visit = book.visit("2026-03-02")
    book.read("visit", "start", visit)
    book.read("visit", "complete", visit, "--minutes", "60")
    book.on("2026-04-01")
    number = book.issue("2026-03-02")
    book.on("2026-04-20")
    book.read("invoice", "void", number, "--reason", "wrong period")
    # 30 minutes beyond the cap at 24.00 per hour. The correction reverses 12.00.
    for window, minutes in ((MARCH, 30), (APRIL, -30)):
        cost = book.report("unfunded-cost", window)[0]
        assert (cost["minutes"], cost["value_cents"]) == (minutes, minutes * 40)
        assert book.report("unfunded-share", window)[0]["unfunded_minutes"] == minutes
    rows = book.read(
        "report", "unfunded", "--by-month", "--from", MARCH[0], "--to", APRIL[1], status=1
    )
    assert [(row["month"], row["minutes"]) for row in rows] == [("2026-03", 30), ("2026-04", -30)]


def test_a_shorter_replacement_does_not_change_closed_hours_or_margin(book: Desk) -> None:
    visit = book.visit("2026-03-02")
    book.read("visit", "start", visit)
    book.read("visit", "complete", visit, "--minutes", "60")
    book.on("2026-04-01")
    number = book.issue("2026-03-02")
    period = ("--from", MARCH[0], "--to", MARCH[1])
    book.read("pay", "run", *period)
    closed = {
        name: book.report(name, MARCH)
        for name in (
            "billing-hours",
            "margin-per-hour",
            "client-margin",
            "funder-margin",
            "client-margin-trend",
            "funder-margin-trend",
            "client-hour-margin",
            "funder-hour-margin",
            "unbilled-care",
            "unfunded-share",
            "task-margin",
            "carer-margin",
            "rate-gap",
            "unit-cost",
            "pay-per-delivered-hour",
        )
    }
    assert closed["margin-per-hour"][0]["margin_cents"] == 900
    book.on("2026-04-20")
    book.read("invoice", "void", number, "--reason", "short visit")
    book.read("pay", "void", *period, "--reason", "short visit")
    book.read("visit", "correct", visit, "--minutes", "55", "--reason", "signed record")
    # The withdrawal is a separate posting from the May replacement.
    book.on("2026-05-01")
    book.issue("2026-03-02")
    book.read("pay", "run", *period)
    for name, original in closed.items():
        assert book.report(name, MARCH) == original, name
    window = (MARCH[0], "2026-05-31")
    hours = book.report("billing-hours", window)
    assert [(r["delivered_minutes"], r["billed_minutes"]) for r in hours] == [
        (60, 60),
        (-5, -60),
        (0, 55),
    ]
    status, table, _ = run(
        book.capture, "report", "billing-hours", "--from", APRIL[0], "--to", APRIL[1]
    )
    assert status == 0
    assert "2026-04 -0:05 -1:00 -0:55" in " ".join(table.split())
    margins = book.report("margin", window)
    assert [(r["revenue_cents"], r["cost_cents"]) for r in margins] == [
        (2400, 1500),
        (-2400, -1500),
        (2200, 1375),
    ]
    for name in ("client-margin-trend", "funder-margin-trend"):
        rows = book.report(name, window)
        assert [(r["billed_cents"], r["pay_cents"]) for r in rows] == [
            (2400, 1500),
            (-2400, -125),
            (2200, 0),
        ]


def test_pre_snapshot_reissue_uses_the_dated_withdrawal(
    desk: str, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    with monkeypatch.context() as old:
        old.setattr(migrations, "MIGRATIONS", migrations.MIGRATIONS[:35])
        book = Desk(capsys, monkeypatch)
    with Database.open(Path(desk)) as database, database.transaction():
        for number, issued, voided, minutes, cents in (
            ("first", "2026-04-01", "2026-04-20", 60, 2400),
            ("second", "2026-04-20", None, 55, 2200),
        ):
            database.execute(
                """INSERT INTO invoices
                   (id, number, funder_id, period_start, period_end, state, issued_on,
                    voided_on, due_on, minutes_billed, subtotal_cents, tax_cents, total_cents,
                    created_at, updated_at)
                   SELECT ?, ?, id, '2026-03-01', '2026-03-31', ?, ?, ?, '2026-05-20',
                          ?, ?, 0, ?, '2026-04-01T00:00:00Z', '2026-04-20T00:00:00Z'
                   FROM funders WHERE reference = 'FUN-001'""",
                (
                    number,
                    number,
                    "void" if voided else "issued",
                    issued,
                    voided,
                    minutes,
                    cents,
                    cents,
                ),
            )
    book.on("2026-05-01")
    book.read("db", "migrate")
    window = (MARCH[0], APRIL[1])
    assert [r["revenue_cents"] for r in book.report("margin", window)] == [2400, -200]
    assert [r["billed_minutes"] for r in book.report("billing-hours", window)] == [60, -5]
    assert book.statement(MARCH)["closing_cents"] == 0
    assert book.statement(APRIL)["closing_cents"] == 2200
