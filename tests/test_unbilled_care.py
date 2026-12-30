"""Care that reached a client and never reached an invoice.

The delivered minutes come from the visits and the billed ones from the invoices issued in the
window, so a client whose care was not billed is a gap the agency's own month can hide.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import unbilled_care
from rotessa.errors import InputError
from rotessa.specs.enums import InvoiceState
from rotessa.store import billing as billing_store
from rotessa.store.database import Database
from rotessa.store.records import Invoice, InvoiceLine
from tests.cli_harness import json_ok, run, seed
from tests.factories import FUNDER_ID, Window, a_visit

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))

WINDOW: Window = {"start": date(2026, 3, 1), "end": date(2026, 3, 31)}


def an_invoice(database: Database, *, minutes: int) -> None:
    """One invoice for the month, with a line for the seeded client."""
    now = CLOCK.now()
    billing_store.insert_invoice(
        database,
        Invoice(
            id="inv_1",
            number="INV-0001",
            funder_id=FUNDER_ID,
            period_start=date(2026, 3, 1),
            period_end=date(2026, 3, 31),
            state=InvoiceState.ISSUED,
            issued_on=date(2026, 3, 31),
            due_on=date(2026, 4, 30),
            minutes_billed=minutes,
            subtotal_cents=minutes * 40,
            tax_cents=0,
            total_cents=minutes * 40,
            credited_cents=0,
            retained_cents=0,
            created_at=now,
            updated_at=now,
        ),
    )
    billing_store.add_line(
        database,
        InvoiceLine(
            id="line_1",
            invoice_id="inv_1",
            position=1,
            client_reference="CLI-0001",
            description="personal care",
            visits=1,
            minutes=minutes,
            rate_cents=2_400,
            amount_cents=minutes * 40,
            funded=True,
        ),
    )


def test_care_delivered_and_not_billed_is_the_gap(database: Database, seeded: None) -> None:
    a_visit(database, CLOCK.now(), day_on=date(2026, 3, 3), minutes=600)
    an_invoice(database, minutes=300)

    report = unbilled_care.unbilled_care(database, **WINDOW)

    assert len(report.rows) == 1
    assert report.rows[0].delivered_minutes == 600
    assert report.rows[0].billed_minutes == 300
    assert report.rows[0].unbilled_minutes == 300
    assert report.rows[0].unbilled_value_cents == 12_000
    assert report.unbilled_value_cents == 12_000


def test_care_with_no_invoice_at_all_is_the_whole_of_it(database: Database, seeded: None) -> None:
    a_visit(database, CLOCK.now(), day_on=date(2026, 3, 3), minutes=600)

    report = unbilled_care.unbilled_care(database, **WINDOW)

    assert report.rows[0].billed_minutes == 0
    assert report.rows[0].unbilled_minutes == 600
    assert report.unbilled_minutes == 600


def test_a_client_billed_for_everything_is_not_in_the_list(
    database: Database, seeded: None
) -> None:
    a_visit(database, CLOCK.now(), day_on=date(2026, 3, 3), minutes=600)
    an_invoice(database, minutes=600)

    assert unbilled_care.unbilled_care(database, **WINDOW).rows == ()


def test_billing_more_than_was_delivered_is_not_a_negative_gap(
    database: Database, seeded: None
) -> None:
    a_visit(database, CLOCK.now(), day_on=date(2026, 3, 3), minutes=300)
    an_invoice(database, minutes=600)

    assert unbilled_care.unbilled_care(database, **WINDOW).rows == ()


def test_a_backwards_window_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        unbilled_care.unbilled_care(database, start=date(2026, 4, 1), end=date(2026, 3, 1))


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(capsys, "report", "unbilled-care", "--from", "2026-03-01", "--to", "2026-03-31")

    assert rows == []


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys, "report", "unbilled-care", "--from", "2026-03-01", "--to", "2026-03-31", "--csv"
    )

    assert status == 0
    assert out.splitlines()[0] == (
        "client_reference,client_name,delivered_minutes,billed_minutes,"
        "unbilled_minutes,unbilled_value_cents"
    )
