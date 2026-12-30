"""Invoices that bill a period the contract no longer covers.

The invoice period comes from the month, not from the contract, so a final invoice can quietly
bill weeks nobody is paying for. The guard stops the plain case at issue, and the report finds the
ones already written, including the periods that only straddle the end.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import billing as billing_rules
from rotessa.domain import invoice_after_contract as after_rules
from rotessa.domain import notice as notice_rules
from rotessa.domain import terms as term_rules
from rotessa.errors import RuleError
from rotessa.specs.enums import InvoiceState
from rotessa.store import billing as billing_store
from rotessa.store.records import Invoice
from tests.cli_harness import json_ok, run, seed
from tests.factories import FUNDER_ID

CLOCK = FrozenClock(datetime(2026, 3, 2, 9, 0, tzinfo=timezone.utc))

MONDAY = date(2026, 3, 2)


def agree_and_serve(database, *, notice_days: int = 7) -> None:
    term_rules.agree_terms(
        database,
        CLOCK,
        funder_reference="FUN-001",
        effective_from=MONDAY,
        minimum_weekly_minutes=900,
        notice_days=notice_days,
        uplift_bp=0,
        note="",
        actor="trial",
    )
    notice_rules.serve_notice(
        database, CLOCK, funder_reference="FUN-001", served_on=MONDAY, note="", actor="trial"
    )


def an_invoice(
    database,
    *,
    number: str,
    period_start: date,
    period_end: date,
    state: InvoiceState = InvoiceState.DRAFT,
    total_cents: int = 120_000,
) -> Invoice:
    invoice = Invoice(
        id=f"inv_{number}",
        number=number,
        funder_id=FUNDER_ID,
        period_start=period_start,
        period_end=period_end,
        state=state,
        issued_on=None,
        due_on=None,
        minutes_billed=600,
        subtotal_cents=total_cents,
        tax_cents=0,
        total_cents=total_cents,
        credited_cents=0,
        retained_cents=0,
        created_at=CLOCK.now(),
        updated_at=CLOCK.now(),
    )
    billing_store.insert_invoice(database, invoice)
    return invoice


def test_issuing_a_period_that_starts_after_the_end_is_refused(database, seeded):
    agree_and_serve(database, notice_days=7)
    an_invoice(
        database, number="INV-1", period_start=date(2026, 4, 1), period_end=date(2026, 4, 30)
    )
    with pytest.raises(RuleError) as caught:
        billing_rules.issue_invoice(database, CLOCK, number="INV-1", actor="trial")
    assert "ended before this invoice period started" in caught.value.message


def test_issuing_a_period_inside_the_contract_is_allowed(database, seeded):
    agree_and_serve(database, notice_days=7)
    an_invoice(database, number="INV-2", period_start=MONDAY, period_end=date(2026, 3, 8))
    invoice = billing_rules.issue_invoice(database, CLOCK, number="INV-2", actor="trial")
    assert invoice.state is InvoiceState.ISSUED


def test_a_period_that_straddles_the_end_is_reported_with_its_days(database, seeded):
    agree_and_serve(database, notice_days=7)
    an_invoice(
        database,
        number="INV-3",
        period_start=date(2026, 3, 1),
        period_end=date(2026, 3, 31),
        state=InvoiceState.ISSUED,
    )
    report = after_rules.invoices_after_contract(
        database, start=date(2026, 3, 1), end=date(2026, 3, 31)
    )
    assert report.invoices == 1
    assert report.wholly_unfunded == 0
    assert report.rows[0].days_after == 22


def test_a_wholly_unfunded_period_is_counted_first(database, seeded):
    agree_and_serve(database, notice_days=7)
    an_invoice(
        database,
        number="INV-4",
        period_start=date(2026, 3, 1),
        period_end=date(2026, 3, 31),
        state=InvoiceState.ISSUED,
        total_cents=50_000,
    )
    an_invoice(
        database,
        number="INV-5",
        period_start=date(2026, 4, 1),
        period_end=date(2026, 4, 30),
        state=InvoiceState.ISSUED,
        total_cents=90_000,
    )
    report = after_rules.invoices_after_contract(
        database, start=date(2026, 3, 1), end=date(2026, 4, 30)
    )
    assert report.invoices == 2
    assert report.wholly_unfunded == 1
    assert report.rows[0].number == "INV-5"
    assert report.total_cents == 140_000


def test_a_void_invoice_is_left_out(database, seeded):
    agree_and_serve(database, notice_days=7)
    an_invoice(
        database,
        number="INV-6",
        period_start=date(2026, 4, 1),
        period_end=date(2026, 4, 30),
        state=InvoiceState.VOID,
    )
    report = after_rules.invoices_after_contract(
        database, start=date(2026, 3, 1), end=date(2026, 4, 30)
    )
    assert report.rows == ()


def test_the_cli_prints_the_report_and_its_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)
    assert (
        run(
            capsys,
            "funder",
            "terms",
            "add",
            "FUN-001",
            "--from",
            "2026-03-02",
            "--minimum-minutes",
            "900",
            "--notice-days",
            "7",
        )[0]
        == 0
    )
    assert run(capsys, "funder", "notice", "serve", "FUN-001", "--on", "2026-03-02")[0] == 0
    rows = json_ok(
        capsys, "report", "invoice-after-contract", "--from", "2026-03-01", "--to", "2026-04-30"
    )
    assert rows == []
    status, out, _ = run(
        capsys,
        "report",
        "invoice-after-contract",
        "--from",
        "2026-03-01",
        "--to",
        "2026-04-30",
        "--csv",
    )
    assert status == 0
    assert out.splitlines()[0] == (
        "invoice_id,number,funder_reference,state,period_start,period_end,ends_on,days_after,"
        "total_cents"
    )
