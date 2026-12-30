"""What each client brought in.

The figure is read from the invoice lines, so it is what the funder was asked for, and a
void invoice asks for nothing.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import client_billing
from rotessa.errors import InputError
from rotessa.specs.enums import InvoiceState
from rotessa.store import billing as billing_store
from rotessa.store.database import Database
from rotessa.store.records import Invoice, InvoiceLine
from tests.cli_harness import json_ok, run, seed
from tests.factories import FUNDER_ID

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))


def an_invoice(
    database: Database,
    *,
    state: InvoiceState = InvoiceState.ISSUED,
    issued_on: date = date(2026, 3, 15),
) -> str:
    """One invoice to hang lines on, written once however many lines a test adds."""
    if billing_store.find_invoice(database, "INV-0001") is not None:
        return "inv_1"
    billing_store.insert_invoice(
        database,
        Invoice(
            id="inv_1",
            number="INV-0001",
            funder_id=FUNDER_ID,
            period_start=date(2026, 3, 1),
            period_end=date(2026, 3, 15),
            state=state,
            issued_on=issued_on,
            due_on=issued_on,
            minutes_billed=600,
            subtotal_cents=24_000,
            tax_cents=0,
            total_cents=24_000,
            credited_cents=0,
            retained_cents=0,
            created_at=CLOCK.now(),
            updated_at=CLOCK.now(),
        ),
    )
    return "inv_1"


def a_line(database: Database, *, client_reference: str, minutes: int, amount_cents: int) -> None:
    """One line on the invoice, for a client, after whatever is already on it."""
    invoice_id = an_invoice(database)
    position = len(billing_store.lines_for(database, invoice_id)) + 1
    billing_store.add_line(
        database,
        InvoiceLine(
            id=f"lin_{client_reference}",
            invoice_id=invoice_id,
            position=position,
            client_reference=client_reference,
            description="personal care",
            visits=4,
            minutes=minutes,
            rate_cents=2_400,
            amount_cents=amount_cents,
            funded=True,
        ),
    )


def test_a_client_line_is_read_as_billing(database: Database, seeded: None) -> None:
    a_line(database, client_reference="CLI-0001", minutes=600, amount_cents=24_000)

    report = client_billing.client_billing(database, start=date(2026, 3, 1), end=date(2026, 3, 31))

    row = report.clients[0]
    assert (row.client_reference, row.minutes, row.amount_cents) == ("CLI-0001", 600, 24_000)
    assert row.rate_cents == 2_400
    assert report.amount_cents == 24_000


def test_a_void_invoice_bills_nothing(database: Database, seeded: None) -> None:
    billing_store.insert_invoice(
        database,
        Invoice(
            id="inv_1",
            number="INV-0001",
            funder_id=FUNDER_ID,
            period_start=date(2026, 3, 1),
            period_end=date(2026, 3, 15),
            state=InvoiceState.VOID,
            issued_on=date(2026, 3, 15),
            due_on=date(2026, 3, 15),
            minutes_billed=600,
            subtotal_cents=24_000,
            tax_cents=0,
            total_cents=24_000,
            credited_cents=0,
            retained_cents=0,
            created_at=CLOCK.now(),
            updated_at=CLOCK.now(),
        ),
    )
    billing_store.add_line(
        database,
        InvoiceLine(
            id="lin_1",
            invoice_id="inv_1",
            position=1,
            client_reference="CLI-0001",
            description="personal care",
            visits=4,
            minutes=600,
            rate_cents=2_400,
            amount_cents=24_000,
            funded=True,
        ),
    )

    report = client_billing.client_billing(database, start=date(2026, 3, 1), end=date(2026, 3, 31))

    assert [(r.client_reference, r.amount_cents) for r in report.clients] == [("CLI-0001", 24_000)]


def test_the_largest_billing_reads_first(database: Database, seeded: None) -> None:
    a_line(database, client_reference="CLI-0002", minutes=60, amount_cents=2_400)
    a_line(database, client_reference="CLI-0001", minutes=600, amount_cents=24_000)

    report = client_billing.client_billing(database, start=date(2026, 3, 1), end=date(2026, 3, 31))

    assert [row.client_reference for row in report.clients] == ["CLI-0001", "CLI-0002"]


def test_a_backwards_window_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        client_billing.client_billing(database, start=date(2026, 4, 1), end=date(2026, 3, 1))


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(capsys, "report", "client-billing", "--from", "2026-03-01", "--to", "2026-03-31")

    assert rows == []


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys, "report", "client-billing", "--from", "2026-03-01", "--to", "2026-03-31", "--csv"
    )

    assert status == 0
    assert out.splitlines() == ["client,lines,minutes,amount_cents,rate_cents"]
