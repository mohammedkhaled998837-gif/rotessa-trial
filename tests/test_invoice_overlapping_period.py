"""A period that shares a day with an existing invoice is refused.

The desk refused only the exactly equal period. A period shifted by a fortnight billed the same
care again, and the overlap report found it afterwards with both amounts claimed.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import billing as billing_rules
from rotessa.errors import RuleError
from tests.cli_harness import a_completed_visit, run, seed

CLOCK = FrozenClock(datetime(2026, 4, 1, 9, 0, tzinfo=timezone.utc))


def build(capsys: pytest.CaptureFixture[str], *, start: str, end: str) -> int:
    return run(
        capsys,
        "invoice",
        "build",
        "--funder",
        "FUN-001",
        "--from",
        start,
        "--to",
        end,
        "--tax-bp",
        "2000",
    )[0]


def test_a_period_that_shares_a_day_with_an_invoice_is_refused(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)
    a_completed_visit(capsys)
    assert build(capsys, start="2026-03-01", end="2026-03-31") == 0
    status, _, err = run(
        capsys,
        "invoice",
        "build",
        "--funder",
        "FUN-001",
        "--from",
        "2026-03-15",
        "--to",
        "2026-04-15",
        "--tax-bp",
        "2000",
    )
    assert status != 0
    assert "overlaps" in err


def test_the_same_period_twice_is_still_refused(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)
    a_completed_visit(capsys)
    assert build(capsys, start="2026-03-01", end="2026-03-31") == 0
    assert build(capsys, start="2026-03-01", end="2026-03-31") != 0


def test_a_void_invoice_does_not_block_the_period_being_billed_again(database, seeded):
    """A void invoice is history: the period it covered is free to be invoiced again."""
    from rotessa.specs.enums import InvoiceState
    from rotessa.store import billing as billing_store
    from rotessa.store import billing_reports
    from rotessa.store.records import Invoice
    from tests.factories import FUNDER_ID

    billing_store.insert_invoice(
        database,
        Invoice(
            id="inv_void",
            number="INV-9",
            funder_id=FUNDER_ID,
            period_start=date(2026, 3, 1),
            period_end=date(2026, 3, 31),
            state=InvoiceState.VOID,
            issued_on=date(2026, 3, 31),
            due_on=date(2026, 4, 30),
            minutes_billed=600,
            subtotal_cents=1_000,
            tax_cents=0,
            total_cents=1_000,
            credited_cents=0,
            retained_cents=0,
            created_at=CLOCK.now(),
            updated_at=CLOCK.now(),
        ),
    )
    assert (
        billing_reports.overlapping_period_invoice(
            database,
            funder_id=FUNDER_ID,
            period_start=date(2026, 3, 1),
            period_end=date(2026, 3, 31),
        )
        is None
    )


def test_the_refusal_names_the_invoice_that_covers_the_days(database, seeded):
    from rotessa.specs.enums import InvoiceState
    from rotessa.store import billing as billing_store
    from rotessa.store.records import Invoice
    from tests.factories import FUNDER_ID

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
            minutes_billed=600,
            subtotal_cents=1_000,
            tax_cents=0,
            total_cents=1_000,
            credited_cents=0,
            retained_cents=0,
            created_at=CLOCK.now(),
            updated_at=CLOCK.now(),
        ),
    )
    with pytest.raises(RuleError) as caught:
        billing_rules.build_invoice(
            database,
            CLOCK,
            funder_reference="FUN-001",
            period_start=date(2026, 3, 20),
            period_end=date(2026, 4, 20),
            actor="trial",
        )
    assert caught.value.hint is not None
    assert "INV-1" in caught.value.hint
