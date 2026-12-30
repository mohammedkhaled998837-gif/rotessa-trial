"""Whether a funder pays early, on time or late: the buckets and the average.

Days to pay averages an early payer and a late one into a number that describes neither, so
the tests pin the three buckets, the sign of the average, and the invoice that has not been
paid off yet.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import billing, payment_behaviour, payments
from rotessa.errors import InputError
from rotessa.store.database import Database
from tests.cli_harness import a_completed_visit, an_issued_invoice, json_ok, run, seed
from tests.factories import a_visit

CLOCK = FrozenClock(datetime(2026, 4, 20, 18, 0, tzinfo=timezone.utc))
MONDAY = date(2026, 3, 2)


@pytest.fixture
def issued(database: Database, seeded: None) -> str:
    """An issued invoice for 24.00, dated 2026-03-09 and due 2026-04-08."""
    a_visit(database, CLOCK.now(), day_on=MONDAY, minutes=60)
    invoice = billing.build_invoice(
        database,
        CLOCK,
        funder_reference="FUN-001",
        period_start=MONDAY,
        period_end=date(2026, 3, 31),
        actor="billing",
    )
    billing.issue_invoice(
        database, CLOCK, number=invoice.number, actor="billing", issued_on=date(2026, 3, 9)
    )
    return invoice.number


def pay(database: Database, number: str, *, on: date) -> None:
    """Pay an invoice off in one go on a day."""
    payments.record_payment(
        database, CLOCK, number=number, amount_cents=2_400, received_on=on, actor="billing"
    )


def test_an_early_payment_is_early(database: Database, issued: str) -> None:
    pay(database, issued, on=date(2026, 4, 1))

    rows = payment_behaviour.payment_behaviour(
        database, start=date(2026, 3, 1), end=date(2026, 3, 31)
    )
    assert rows == []
    rows = payment_behaviour.payment_behaviour(
        database, start=date(2026, 4, 1), end=date(2026, 4, 30)
    )

    assert (rows[0].settled, rows[0].early, rows[0].late) == (1, 1, 0)
    assert rows[0].average_days == -7


def test_a_late_payment_is_late(database: Database, issued: str) -> None:
    pay(database, issued, on=date(2026, 4, 18))

    rows = payment_behaviour.payment_behaviour(
        database, start=date(2026, 3, 1), end=date(2026, 3, 31)
    )
    assert rows == []
    rows = payment_behaviour.payment_behaviour(
        database, start=date(2026, 4, 1), end=date(2026, 4, 30)
    )

    assert rows[0].late == 1
    assert rows[0].late_bp == 10_000
    assert rows[0].average_days == 10


def test_a_payment_on_the_due_date_is_on_time(database: Database, issued: str) -> None:
    pay(database, issued, on=date(2026, 4, 8))

    rows = payment_behaviour.payment_behaviour(
        database, start=date(2026, 3, 1), end=date(2026, 3, 31)
    )
    assert rows == []
    rows = payment_behaviour.payment_behaviour(
        database, start=date(2026, 4, 1), end=date(2026, 4, 30)
    )

    assert (rows[0].on_time, rows[0].early, rows[0].late) == (1, 0, 0)
    assert rows[0].average_days == 0


def test_an_unpaid_invoice_is_not_behaviour(database: Database, issued: str) -> None:
    rows = payment_behaviour.payment_behaviour(
        database, start=date(2026, 3, 1), end=date(2026, 3, 31)
    )

    assert rows == []


def test_a_backwards_window_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        payment_behaviour.payment_behaviour(database, start=date(2026, 4, 1), end=date(2026, 3, 1))


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)
    a_completed_visit(capsys)
    number = an_issued_invoice(capsys)
    assert run(capsys, "invoice", "pay", number, "--amount", "24.00", "--on", "2026-04-01")[0] == 0

    rows = json_ok(
        capsys, "report", "payment-behaviour", "--from", "2026-03-01", "--to", "2026-03-31"
    )

    assert rows == []
    rows = json_ok(
        capsys, "report", "payment-behaviour", "--from", "2026-04-01", "--to", "2026-04-30"
    )
    assert rows[0]["funder"] == "FUN-001"
    assert rows[0]["early"] == 1


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)
    a_completed_visit(capsys)
    an_issued_invoice(capsys)

    status, out, _ = run(
        capsys, "report", "payment-behaviour", "--from", "2026-03-01", "--to", "2026-03-31", "--csv"
    )

    assert status == 0
    assert out.splitlines()[0] == ("funder,settled,early,on_time,late,average_days,late_percent")
