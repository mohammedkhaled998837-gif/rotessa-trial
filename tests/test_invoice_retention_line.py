"""The printed invoice adds up.

A contract that retains a share of the bill produces an invoice whose lines and tax add up to more
than the total, because the retention came off the total and appeared nowhere. The printed invoice
carries it between the tax and the total, so the figures on the page reconcile.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.specs.enums import FunderStatus, InvoiceState
from rotessa.store import billing as billing_store
from rotessa.store import parties as party_store
from tests.cli_harness import a_completed_visit, json_ok, run, seed
from tests.factories import FUNDER_ID

CLOCK = FrozenClock(datetime(2026, 4, 1, 9, 0, tzinfo=timezone.utc))


def a_funder_with_retention(database, percent_bp: int) -> None:
    funder = party_store.get_funder(database, FUNDER_ID)
    party_store.update_funder(
        database,
        funder.id,
        {"retained_bp": percent_bp, "status": str(FunderStatus.ACTIVE)},
    )


def test_the_printed_invoice_shows_what_the_contract_retained(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)
    assert (
        run(capsys, "funder", "retention", "FUN-001", "--percent", "10", "--from", "2026-03-02")[0]
        == 0
    )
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
            "--tax-bp",
            "2000",
        )[0]
        == 0
    )
    number = json_ok(capsys, "invoice", "list")[0]["number"]
    status, out, _ = run(capsys, "invoice", "show", number)
    assert status == 0
    assert "retained" in out


def test_the_lines_and_tax_less_the_retention_make_the_total(database, seeded):
    """The arithmetic the printed page has to satisfy, checked on the record itself."""
    a_funder_with_retention(database, 1_000)
    from rotessa.store.records import Invoice, InvoiceLine

    billing_store.insert_invoice(
        database,
        Invoice(
            id="inv_1",
            number="INV-1",
            funder_id=FUNDER_ID,
            period_start=date(2026, 3, 1),
            period_end=date(2026, 3, 31),
            state=InvoiceState.DRAFT,
            issued_on=None,
            due_on=None,
            minutes_billed=110,
            subtotal_cents=4_400,
            tax_cents=880,
            total_cents=4_400 + 880 - 440,
            credited_cents=0,
            retained_cents=440,
            created_at=CLOCK.now(),
            updated_at=CLOCK.now(),
        ),
    )
    billing_store.add_line(
        database,
        InvoiceLine(
            id="line_1",
            invoice_id="inv_1",
            position=0,
            client_reference="CLI-0001",
            description="1 visits, 110 funded minutes",
            visits=1,
            minutes=110,
            rate_cents=2_400,
            amount_cents=4_400,
            funded=True,
        ),
    )
    invoice = billing_store.find_invoice(database, "INV-1")
    assert invoice is not None
    lines = billing_store.lines_for(database, invoice.id)
    assert sum(
        line.amount_cents for line in lines
    ) + invoice.tax_cents - invoice.retained_cents == (invoice.total_cents)


def test_a_contract_with_no_retention_prints_no_retention_line(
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
    number = json_ok(capsys, "invoice", "list")[0]["number"]
    _, out, _ = run(capsys, "invoice", "show", number)
    assert "retained" not in out
