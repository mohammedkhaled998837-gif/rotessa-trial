"""Invoice lines billed to a client reference nobody owns."""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import invoice_line_unknown_client
from rotessa.specs.enums import InvoiceState
from rotessa.store import billing as billing_store
from rotessa.store.database import Database
from rotessa.store.records import Invoice, InvoiceLine
from tests.cli_harness import json_ok, run, seed
from tests.factories import FUNDER_ID

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))


def an_invoice_with_a_line(database: Database, *, client_reference: str) -> None:
    """One invoice carrying a single line for whatever reference is given."""
    billing_store.insert_invoice(
        database,
        Invoice(
            id="inv_1",
            number="INV-500",
            funder_id=FUNDER_ID,
            period_start=date(2026, 1, 1),
            period_end=date(2026, 1, 14),
            state=InvoiceState.ISSUED,
            issued_on=date(2026, 1, 15),
            due_on=date(2026, 2, 14),
            minutes_billed=600,
            subtotal_cents=12_000,
            tax_cents=0,
            total_cents=12_000,
            credited_cents=0,
            retained_cents=0,
            created_at=CLOCK.now(),
            updated_at=CLOCK.now(),
        ),
    )
    billing_store.add_line(
        database,
        InvoiceLine(
            id="ln_1",
            invoice_id="inv_1",
            position=0,
            client_reference=client_reference,
            description="morning calls",
            visits=6,
            minutes=360,
            rate_cents=2_000,
            amount_cents=12_000,
            funded=True,
        ),
    )


def test_a_line_naming_nobody_is_listed(database: Database, seeded: None) -> None:
    an_invoice_with_a_line(database, client_reference="CLI-9999")

    report = invoice_line_unknown_client.invoice_line_unknown_client(database)

    assert report.lines == 1
    assert report.rows[0].client_reference == "CLI-9999"
    assert report.amount_cents == 12_000


def test_a_line_naming_a_real_client_is_left_out(database: Database, seeded: None) -> None:
    an_invoice_with_a_line(database, client_reference="CLI-0001")

    assert invoice_line_unknown_client.invoice_line_unknown_client(database).rows == ()


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    assert isinstance(json_ok(capsys, "report", "invoice-line-unknown-client"), list)


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(capsys, "report", "invoice-line-unknown-client", "--csv")

    assert status == 0
    assert out.splitlines()[0] == (
        "invoice_reference,funder_reference,client_reference,description,amount,state"
    )
