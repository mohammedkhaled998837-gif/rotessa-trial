"""What the arguments came to: the disputes a period settled.

An outcome report is only honest if a settlement is counted in the month it was decided,
so the tests pin the window, the two sides of a settlement, the days an argument ran,
and the per-funder split that says who is querying everything.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import billing, dispute_outcomes, disputes
from rotessa.errors import InputError
from rotessa.store.database import Database
from tests.cli_harness import a_completed_visit, an_issued_invoice, json_ok, run, seed
from tests.factories import a_visit

CLOCK = FrozenClock(datetime(2026, 4, 20, 18, 0, tzinfo=timezone.utc))
MONDAY = date(2026, 3, 2)


@pytest.fixture
def issued(database: Database, seeded: None) -> str:
    """An issued invoice for 24.00, dated 2026-03-09."""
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


def a_settled_dispute(
    database: Database,
    number: str,
    *,
    amount_cents: int = 600,
    opened_on: date = date(2026, 3, 10),
    resolved_on: date = date(2026, 3, 20),
    outcome: str = "accepted",
) -> None:
    """One argument, opened and then decided."""
    dispute = disputes.open_dispute(
        database,
        CLOCK,
        number=number,
        amount_cents=amount_cents,
        reason="visit not signed for",
        actor="billing",
        opened_on=opened_on,
    )
    disputes.settle_dispute(
        database,
        CLOCK,
        dispute_id=dispute.id,
        outcome=outcome,
        actor="billing",
        resolved_on=resolved_on,
    )


def test_a_settlement_is_counted_in_the_month_it_was_decided(
    database: Database, issued: str
) -> None:
    a_settled_dispute(database, issued, opened_on=date(2026, 2, 20), resolved_on=date(2026, 3, 5))

    march = dispute_outcomes.settled(database, start=date(2026, 3, 1), end=date(2026, 3, 31))
    february = dispute_outcomes.settled(database, start=date(2026, 2, 1), end=date(2026, 2, 28))

    assert [row.invoice_number for row in march] == [issued]
    assert february == []


def test_the_two_sides_of_a_settlement_are_kept_apart(database: Database, issued: str) -> None:
    a_settled_dispute(database, issued, amount_cents=600, outcome="accepted")

    rows = dispute_outcomes.settled(database, start=date(2026, 3, 1), end=date(2026, 3, 31))
    outcome = dispute_outcomes.summarise(rows)

    assert outcome.accepted_cents == 600
    assert outcome.rejected_cents == 0
    assert outcome.accepted_count == 1
    assert outcome.conceded_bp == 10_000


def test_an_argument_that_is_held_is_not_money_given_up(database: Database, issued: str) -> None:
    a_settled_dispute(database, issued, amount_cents=600, outcome="rejected")

    rows = dispute_outcomes.settled(database, start=date(2026, 3, 1), end=date(2026, 3, 31))
    outcome = dispute_outcomes.summarise(rows)

    assert outcome.accepted_cents == 0
    assert outcome.rejected_cents == 600
    assert outcome.conceded_bp == 0


def test_the_days_open_are_the_days_it_ran(database: Database, issued: str) -> None:
    a_settled_dispute(database, issued, opened_on=date(2026, 3, 2), resolved_on=date(2026, 3, 12))

    rows = dispute_outcomes.settled(database, start=date(2026, 3, 1), end=date(2026, 3, 31))
    outcome = dispute_outcomes.summarise(rows)

    assert rows[0].days_open == 10
    assert outcome.average_days_open == 10


def test_an_open_argument_is_not_a_settlement(database: Database, issued: str) -> None:
    disputes.open_dispute(
        database,
        CLOCK,
        number=issued,
        amount_cents=600,
        reason="visit not signed for",
        actor="billing",
        opened_on=date(2026, 3, 10),
    )

    rows = dispute_outcomes.settled(database, start=date(2026, 3, 1), end=date(2026, 3, 31))

    assert rows == []


def test_the_settlements_split_per_funder(database: Database, issued: str) -> None:
    a_settled_dispute(database, issued, amount_cents=600)

    rows = dispute_outcomes.settled(database, start=date(2026, 3, 1), end=date(2026, 3, 31))
    funders = dispute_outcomes.by_funder(rows)

    assert [(row.funder_reference, row.accepted_cents, row.settled_count) for row in funders] == [
        ("FUN-001", 600, 1)
    ]


def test_a_backwards_window_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        dispute_outcomes.settled(database, start=date(2026, 4, 1), end=date(2026, 3, 1))


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)
    a_completed_visit(capsys)
    number = an_issued_invoice(capsys)
    opened = json_ok(
        capsys,
        "invoice",
        "dispute",
        number,
        "--amount",
        "6.00",
        "--reason",
        "not signed",
        "--on",
        "2026-03-10",
    )
    assert (
        run(
            capsys,
            "invoice",
            "settle",
            opened["dispute"]["id"],
            "--outcome",
            "accepted",
            "--on",
            "2026-03-20",
        )[0]
        == 0
    )

    payload = json_ok(
        capsys, "report", "dispute-outcomes", "--from", "2026-03-01", "--to", "2026-03-31"
    )

    assert payload["settled"] == 1
    assert payload["conceded_cents"] == 600
    assert payload["conceded_bp"] == 10_000
    assert payload["average_days_open"] == 10


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)
    a_completed_visit(capsys)
    number = an_issued_invoice(capsys)
    opened = json_ok(
        capsys,
        "invoice",
        "dispute",
        number,
        "--amount",
        "6.00",
        "--reason",
        "not signed",
        "--on",
        "2026-03-10",
    )
    assert (
        run(
            capsys,
            "invoice",
            "settle",
            opened["dispute"]["id"],
            "--outcome",
            "rejected",
            "--on",
            "2026-03-20",
        )[0]
        == 0
    )

    status, out, _ = run(
        capsys,
        "report",
        "dispute-outcomes",
        "--from",
        "2026-03-01",
        "--to",
        "2026-03-31",
        "--csv",
    )

    assert status == 0
    assert out.splitlines()[0] == "invoice,funder,amount,opened,settled,days,outcome,reason"
    assert out.splitlines()[1].startswith("INV-2026-00001,FUN-001,6.00,2026-03-10,2026-03-20,10,")
    assert out.splitlines()[1].endswith(",rejected,not signed")
