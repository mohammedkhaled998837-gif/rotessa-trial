"""Own-day invoice terms, payroll rates and correction history through public commands."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from rotessa.errors import InputError
from rotessa.store import audit, carers, migrations, parties
from rotessa.store.database import Database
from tests.cli_harness import run
from tests.test_closed_period import Desk

DEC = ("--from", "2026-12-01", "--to", "2026-12-31")
BUILD = ("invoice", "build", "--funder", "FUN-001", *DEC)
JAN = "2027-01-01"
CARE = "2026-12-07"


@pytest.fixture
def book(desk: str, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch) -> Desk:
    return Desk(capsys, monkeypatch)


def care(book: Desk, rate: str = "16.00", *, minutes: int = 600) -> str:
    book.on(CARE)
    book.read("funder", "rate", "FUN-001", "--from", "2026-12-01", "--rate", rate)
    book.read("funder", "cap", "FUN-001", "--from", "2026-12-01", "--funded-minutes", "600")
    visit = book.visit(CARE)
    book.read("visit", "start", visit)
    book.read("visit", "complete", visit, "--minutes", str(minutes), "--allow-long")
    return visit


def issue(book: Desk, *options: str) -> dict[str, Any]:
    draft = book.read(*BUILD, *options)
    return dict(book.read("invoice", "issue", draft["number"]))


def original(book: Desk) -> dict[str, Any]:
    care(book)
    book.on("2026-12-31")
    bill = issue(book, "--description", "Home car")
    assert (bill["minutes_billed"], bill["subtotal_cents"], bill["total_cents"]) == (
        600,
        16000,
        16000,
    )
    book.on("2027-01-06")
    return bill


def replace_bill(book: Desk, bill: dict[str, Any], *options: str) -> dict[str, Any]:
    book.read("invoice", "void", bill["number"], "--reason", "correction")
    result = issue(book, "--description", "Home care", *options)
    assert result["pricing"]["replaces_number"] == bill["number"]
    return result


def change_terms(book: Desk) -> None:
    book.read("settings", "set", "tax.default_bp", "1400")
    book.read("funder", "retention", "FUN-001", "--percent", "10", "--from", JAN)
    book.read("funder", "cap", "FUN-001", "--from", JAN, "--funded-minutes", "300")


def test_12_tax_default_cannot_reprice_a_word(book: Desk) -> None:
    bill = original(book)
    book.read("settings", "set", "tax.default_bp", "1400")
    replacement = replace_bill(book, bill)
    assert bill["lines"][0]["description"] == "Home car - 1 visit, 600 funded minutes"
    assert replacement["lines"][0]["description"] == "Home care - 1 visit, 600 funded minutes"
    assert (replacement["tax_cents"], replacement["total_cents"]) == (0, 16000)
    months = book.report("invoice-tax", ("2026-12-01", "2027-01-31"))
    assert [m["total_cents"] for m in months] == [16000, 0]


def test_12_retention_in_january_cannot_reduce_december(book: Desk) -> None:
    bill = original(book)
    book.read("funder", "retention", "FUN-001", "--percent", "10")
    replacement = replace_bill(book, bill)
    assert (replacement["retained_cents"], replacement["total_cents"]) == (0, 16000)


def test_12_cap_in_january_cannot_halve_december(book: Desk) -> None:
    bill = original(book)
    book.read("funder", "cap", "FUN-001", "--from", JAN, "--funded-minutes", "300")
    replacement = replace_bill(book, bill)
    assert (replacement["minutes_billed"], replacement["total_cents"]) == (600, 16000)


def test_12_all_three_changes_and_another_replacement(book: Desk) -> None:
    bill = original(book)
    change_terms(book)
    replacement = replace_bill(book, bill)
    assert replacement["total_cents"] - bill["total_cents"] == 0
    # Even an amended schedule for the original days cannot rewrite saved terms.
    book.read("funder", "cap", "FUN-001", "--from", CARE, "--minutes", "300")
    book.read("funder", "retention", "FUN-001", "--from", CARE, "--percent", "10")
    again = replace_bill(book, replacement)
    assert (
        again["subtotal_cents"],
        again["tax_cents"],
        again["retained_cents"],
        again["total_cents"],
    ) == (16000, 0, 0, 16000)
    assert book.statement(("2027-01-01", "2027-01-31"))["closing_cents"] == 16000


def test_12_nine_corrected_hours_keep_the_delivery_rate(book: Desk) -> None:
    visit = care(book)
    book.on("2026-12-31")
    bill = issue(book)
    assert bill["total_cents"] == 16000
    book.on("2027-01-06")
    book.read("funder", "rate", "FUN-001", "--from", JAN, "--rate", "20.00")
    correction = ("visit", "correct", visit, "--minutes", "540", "--reason", "nine hours delivered")
    book.refuse(*correction, message="covered by invoice")
    book.read("invoice", "void", bill["number"], "--reason", "time")
    book.read(*correction)
    new = issue(book)
    assert (new["minutes_billed"], new["lines"][0]["rate_cents"], new["total_cents"]) == (
        540,
        1600,
        14400,
    )
    assert [r["total_cents"] for r in book.report("invoice-tax", ("2027-01-01", "2027-01-31"))] == [
        -1600
    ]


def test_12_carer_rerun_keeps_delivery_rate(book: Desk) -> None:
    visit = care(book)
    book.on("2026-12-31")
    assert book.read("pay", "run", *DEC)[0]["amount_cents"] == 15000
    book.on("2027-01-06")
    book.read("carer", "rate", "CAR-0001", "--from", JAN, "--rate", "20.00")
    book.refuse(
        "visit", "correct", visit, "--minutes", "540", "--reason", "time", message="pay run"
    )
    book.read("pay", "void", *DEC, "--reason", "check hours")
    result = book.read("pay", "run", *DEC)[0]
    assert (result["minutes"], result["amount_cents"]) == (600, 15000)


def test_12a_one_thousand_at_ten_percent_stays_one_thousand(book: Desk) -> None:
    # 10 x 100, plus 100 tax less 100 retention, with tax later raised to 20%.
    book.on("2026-12-01")
    book.read("settings", "set", "tax.default_bp", "1000")
    book.read("funder", "retention", "FUN-001", "--percent", "10")
    care(book, "100.00")
    book.on("2026-12-31")
    bill = issue(book, "--description", "Home car")
    book.on(JAN)
    book.read("settings", "set", "tax.default_bp", "2000")
    replacement = replace_bill(book, bill)
    for row in (bill, replacement):
        assert (row["tax_cents"], row["retained_cents"], row["total_cents"]) == (
            10000,
            10000,
            100000,
        )


def test_12b_nine_at_one_hundred_after_rise_to_130(book: Desk) -> None:
    visit = care(book, "100.00")
    book.on("2026-12-31")
    bill = issue(book)
    assert bill["total_cents"] == 100000
    book.on(JAN)
    book.read("funder", "rate", "FUN-001", "--from", JAN, "--rate", "130.00")
    book.read("invoice", "void", bill["number"], "--reason", "duration")
    book.read("visit", "correct", visit, "--minutes", "540", "--reason", "nine hours")
    assert issue(book)["total_cents"] == 90000


def test_manual_tax_is_visible_audited_and_carried(book: Desk, desk: str) -> None:
    bill = original(book)
    change_terms(book)
    corrected = replace_bill(book, bill, "--tax-bp", "1400", "--tax-reason", "tax correction")
    assert (corrected["tax_cents"], corrected["retained_cents"], corrected["total_cents"]) == (
        2240,
        0,
        18240,
    )
    assert corrected["pricing"]["tax_reason"] == "tax correction"
    status, out, _ = run(book.capture, "invoice", "show", corrected["number"])
    assert status == 0 and "manual tax 1400 bp" in out and "tax correction" in out
    with Database.open(Path(desk)) as database:
        entries = audit.entries_for(database, entity="invoice", entity_id=corrected["id"])
        build = next(row for row in entries if row.action == "invoice.build")
        assert build.detail["pricing"]["tax_reason"] == "tax correction"
    assert replace_bill(book, corrected)["total_cents"] == 18240
    assert book.read("db", "check")["ok"]


def test_first_bill_uses_service_day_then_new_period_uses_new_terms(book: Desk) -> None:
    care(book)
    book.on(JAN)
    change_terms(book)
    assert issue(book)["total_cents"] == 16000
    day = "2027-01-04"
    book.on(day)
    visit = book.visit(day)
    book.read("visit", "start", visit)
    book.read("visit", "complete", visit, "--minutes", "600", "--allow-long")
    new = book.read("invoice", "build", "--funder", "FUN-001", "--from", day, "--to", day)
    # 5 x 16 = 80, plus 11.20 tax less 8.00 retention.
    assert (
        new["minutes_billed"],
        new["subtotal_cents"],
        new["tax_cents"],
        new["retained_cents"],
        new["total_cents"],
    ) == (300, 8000, 1120, 800, 8320)
    for day, cap, held in [(CARE, 600, 0), (JAN, 300, 1000)]:
        info = book.read("report", "contract-terms", "--as-of", day)[0]
        assert (info["funded_minutes_per_week"], info["retained_bp"]) == (cap, held)


def test_base_hourly_rates_are_immutable_even_before_first_schedule(book: Desk, desk: str) -> None:
    with Database.open(Path(desk)) as db:
        f = parties.find_funder(db, "FUN-001")
        c = carers.find(db, "CAR-0001")
        assert f and c
        with pytest.raises(InputError, match="unknown column"):
            parties.update_funder(db, f.id, {"hourly_rate_cents": 2000})
        with pytest.raises(InputError, match="unknown column"):
            carers.update(db, c.id, {"pay_rate_cents": 2000})
    book.on(CARE)
    visit = book.visit(CARE)
    book.read("visit", "start", visit)
    book.read("visit", "complete", visit)
    book.on(JAN)
    book.read("funder", "rate", "FUN-001", "--from", JAN, "--rate", "20.00")
    book.read("carer", "rate", "CAR-0001", "--from", JAN, "--rate", "20.00")
    assert issue(book)["total_cents"] == 2400
    assert book.read("pay", "run", *DEC)[0]["amount_cents"] == 1500


def test_reject_backdated_rates_on_billed_or_paid_work(book: Desk) -> None:
    bill = original(book)
    book.read("pay", "run", *DEC)
    book.read("pay", "paid", *DEC)
    book.refuse(
        "funder", "rate", "FUN-001", "--from", CARE, "--rate", "20.00", message=bill["number"]
    )
    book.refuse("carer", "rate", "CAR-0001", "--from", CARE, "--rate", "20.00", message="pay run")
    book.read("invoice", "void", bill["number"], "--reason", "word")
    book.refuse(
        "funder", "rate", "FUN-001", "--from", CARE, "--rate", "20.00", message=bill["number"]
    )
    assert len(book.read("funder", "rates", "FUN-001")) == 1
    assert book.read("carer", "rates", "CAR-0001") == []
    assert issue(book)["total_cents"] == 16000


def test_v35_upgrade_records_known_values_only_from_migration(
    desk: str, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    with monkeypatch.context() as old:
        old.setattr(migrations, "MIGRATIONS", migrations.MIGRATIONS[:35])
        book = Desk(capsys, monkeypatch)
    with Database.open(Path(desk)) as db, db.transaction():
        assert migrations.schema_version(db) == 35
        db.execute("UPDATE funders SET retained_bp = 1000, funded_minutes_per_week = 300")
        db.execute("""INSERT INTO settings(key, value, updated_at)
                    VALUES ('tax.default_bp','14.00','2026-12-31T11:00:00Z')""")
        db.execute("""INSERT INTO invoices
            (id,number,funder_id,period_start,period_end,state,issued_on,due_on,minutes_billed,
             subtotal_cents,tax_cents,total_cents,created_at,updated_at,voided_on)
            SELECT 'legacy','INV-OLD',id,'2026-12-01','2026-12-31','void','2026-12-31',
                   '2027-01-30',600,16000,0,16000,'2026-12-31T11:00:00Z',
                   '2027-01-01T09:00:00Z','2027-01-01' FROM funders""")
    # Local January 1 is still December 31 in the UTC audit log.
    book.env.setenv("ROTESSA_NOW", "2027-01-01T00:01:00+02:00")
    result = book.read("db", "migrate")
    assert result["applied"] == [36, 37]
    assert result["term_notices"] == [
        "FUN-001: retention and weekly cap history not recorded before 2027-01-01",
        "default tax history not recorded before 2027-01-01",
        "1 existing invoice(s): original pricing terms not recorded",
    ]
    assert book.read("db", "migrate")["applied"] == []
    assert book.read("db", "check")["ok"]
    assert (
        book.read("invoice", "show", "INV-OLD")["pricing_notice"]
        == "original pricing terms not recorded"
    )
    book.refuse(*BUILD, message="original pricing terms not recorded")
    book.refuse("report", "contract-terms", "--as-of", "2026-12-31", message="history not recorded")
    current = book.read("report", "contract-terms", "--as-of", JAN)[0]
    assert (current["funded_minutes_per_week"], current["retained_bp"]) == (300, 1000)
    day = "2027-01-04"
    book.on(day)
    visit = book.visit(day)
    book.read("visit", "start", visit)
    book.read("visit", "complete", visit, "--minutes", "600", "--allow-long")
    new = book.read("invoice", "build", "--funder", "FUN-001", "--from", day, "--to", day)
    # The original base of 24.00 x 5 hours = 120.00 + 16.80 - 12.00.
    assert (new["minutes_billed"], new["tax_cents"], new["retained_cents"], new["total_cents"]) == (
        300,
        1680,
        1200,
        12480,
    )


def test_mid_period_change_prices_each_delivery_and_freezes_both_spans(book: Desk) -> None:
    care(book, minutes=300)
    book.on("2026-12-10")
    book.read("settings", "set", "tax.default_bp", "1400")
    book.read("funder", "retention", "FUN-001", "--percent", "10")
    book.read("funder", "cap", "FUN-001", "--from", "2026-12-10", "--minutes", "300")
    day = "2026-12-14"
    book.on(day)
    visit = book.visit(day)
    book.read("visit", "start", visit)
    book.read("visit", "complete", visit, "--minutes", "600", "--allow-long")
    book.on("2026-12-31")
    bill = issue(book)
    # Week 1 gives 80.00 at zero tax and retention. Week 2 gives 80 + 11.20 - 8.
    assert (
        bill["minutes_billed"],
        bill["tax_cents"],
        bill["retained_cents"],
        bill["total_cents"],
    ) == (600, 1120, 800, 16320)
    book.on(JAN)
    book.read("settings", "set", "tax.default_bp", "0")
    book.read("funder", "retention", "FUN-001", "--from", "2026-12-10", "--percent", "0")
    book.read("funder", "cap", "FUN-001", "--from", "2026-12-10", "--unlimited")
    new = replace_bill(book, bill)
    assert new["total_cents"] == 16320
    for term in ("tax", "retention", "cap"):
        assert new["pricing"][term] == bill["pricing"][term]


def test_midweek_change_does_not_restart_the_cap(book: Desk) -> None:
    care(book, minutes=180)
    day = "2026-12-08"
    book.on(day)
    book.read(
        "plan",
        "line",
        "CLI-0001",
        "--weekday",
        "tue",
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
    book.read("funder", "cap", "FUN-001", "--from", day, "--minutes", "300")
    visit = book.visit(day)
    book.read("visit", "start", visit)
    book.read("visit", "complete", visit, "--minutes", "300", "--allow-long")
    book.on("2026-12-31")
    # The first 180 minutes leave only 120 of the new limit. 300 / 60 x 16.
    bill = issue(book)
    assert (bill["minutes_billed"], bill["subtotal_cents"]) == (300, 8000)
    assert [r["minutes"] for r in bill["lines"]] == [300, 180]


def test_manual_zero_is_distinct_from_omitting_tax(book: Desk) -> None:
    book.on("2026-12-01")
    book.read("settings", "set", "tax.default_bp", "1400")
    care(book)
    book.on("2026-12-31")
    bill = issue(book)
    assert bill["tax_cents"] == 2240
    book.on(JAN)
    book.read("invoice", "void", bill["number"], "--reason", "wrong tax")
    book.refuse(*BUILD, "--tax-reason", "missing rate", message="manual tax rate")
    new = issue(book, "--tax-bp", "0")
    assert new["pricing"]["tax_reason"] == "manual tax override"
    assert new["total_cents"] == 16000
    assert replace_bill(book, new)["tax_cents"] == 0


def test_first_period_before_retention_and_future_cap(book: Desk) -> None:
    care(book)
    book.on(JAN)
    book.read("funder", "retention", "FUN-001", "--percent", "10")
    book.read("funder", "cap", "FUN-001", "--from", "2027-02-01", "--minutes", "0")
    assert issue(book)["retained_cents"] == 0
    today = book.read("funder", "list")[0]
    assert (today["retained_bp"], today["funded_minutes_per_week"]) == (1000, 600)
    book.on("2027-02-01")
    assert book.read("funder", "list")[0]["funded_minutes_per_week"] == 0
    book.read("funder", "cap", "FUN-001", "--from", "2027-02-02", "--unlimited")
    book.on("2027-02-02")
    assert book.read("funder", "list")[0]["funded_minutes_per_week"] is None
    book.refuse(
        "funder", "cap", "FUN-001", "--from", "2027-02-03", "--minutes", "-1", message="negative"
    )


def test_rate_guard_observes_next_start_and_other_owners(book: Desk) -> None:
    bill = original(book)
    # A November start ends at the existing December 1 change.
    book.read("funder", "rate", "FUN-001", "--from", "2026-11-01", "--rate", "20.00")
    book.read("funder", "add", "--name", "Other", "--rate", "16.00")
    book.read("funder", "rate", "FUN-002", "--from", CARE, "--rate", "20.00")
    assert replace_bill(book, bill)["total_cents"] == 16000


def test_nonzero_terms_recalculate_on_nine_hours_after_restore(book: Desk, tmp_path: Path) -> None:
    book.on("2026-12-01")
    book.read("settings", "set", "tax.default_bp", "1400")
    book.read("funder", "retention", "FUN-001", "--percent", "10")
    visit = care(book)
    book.on("2026-12-31")
    bill = issue(book)
    # 160.00 + 22.40 - 16.00.
    assert bill["total_cents"] == 16640
    backup = str(tmp_path / "saved.db")
    book.read("db", "backup", backup)
    book.env.setenv("ROTESSA_DB", str(tmp_path / "fresh.db"))
    book.read("db", "restore", backup, "--force")
    book.on(JAN)
    book.read("settings", "set", "tax.default_bp", "0")
    book.read("funder", "retention", "FUN-001", "--percent", "0")
    book.read("funder", "cap", "FUN-001", "--from", JAN, "--minutes", "300")
    book.read("funder", "rate", "FUN-001", "--from", JAN, "--rate", "20.00")
    book.read("invoice", "void", bill["number"], "--reason", "hours")
    book.read("visit", "correct", visit, "--minutes", "540", "--reason", "nine hours")
    new = issue(book)
    # 9 x 16 = 144.00. 14% gives 20.16 and 10% gives 14.40.
    assert (new["subtotal_cents"], new["tax_cents"], new["retained_cents"], new["total_cents"]) == (
        14400,
        2016,
        1440,
        14976,
    )
    assert [r["total_cents"] for r in book.report("invoice-tax", ("2026-12-01", "2027-01-31"))] == [
        16640,
        -1664,
    ]
    assert book.read("db", "check")["ok"]


def test_same_day_change_preserves_first_invoice_and_reprices_only_new_work(book: Desk) -> None:
    care(book)
    book.on("2026-12-31")
    bill = issue(book)
    book.read("settings", "set", "tax.default_bp", "1400")
    book.read("funder", "retention", "FUN-001", "--percent", "10", "--from", CARE)
    book.read("funder", "cap", "FUN-001", "--from", CARE, "--minutes", "0")
    new = replace_bill(book, bill)
    assert (new["minutes_billed"], new["retained_cents"], new["total_cents"]) == (600, 0, 16000)
    day = "2027-01-04"
    book.on(day)
    visit = book.visit(day)
    book.read("visit", "start", visit)
    book.read("visit", "complete", visit)
    other = book.read("invoice", "build", "--funder", "FUN-001", "--from", day, "--to", day)
    assert (other["minutes_billed"], other["total_cents"]) == (0, 0)
    assert other["lines"][0]["funded"] is False
    assert other["lines"][0]["minutes"] == 60


def test_zero_tax_overrides_later_default_without_changing_the_saved_rate(book: Desk) -> None:
    book.on("2026-12-01")
    book.read("settings", "set", "tax.default_bp", "1400")
    care(book)
    book.on("2026-12-31")
    first = issue(book, "--tax-bp", "0", "--tax-reason", "zero rate")
    assert first["total_cents"] == 16000
    book.on(JAN)
    book.read("settings", "set", "tax.default_bp", "2000")
    new = replace_bill(book, first)
    assert new["pricing"]["tax_reason"] == "zero rate"
    assert new["tax_cents"] == 0
    assert book.read("invoice", "show", first["number"])["pricing"] == first["pricing"]
