"""Money a funder holds back while they query it, and what it does to the rest.

A dispute is the third answer to an invoice after paid and credited: part of the
claim is neither owed nor conceded. That makes it a money rule with two
neighbours, so the tests here read it beside a payment, beside a credit note, and
against every figure that claims to know what is owed.
"""

from __future__ import annotations

import json
from datetime import date, datetime, timedelta, timezone

import pytest

from rotessa.cli.main import main
from rotessa.clock import FrozenClock
from rotessa.domain import billing, disputes, money_reports, money_views, payments, statement
from rotessa.metrics import counters
from rotessa.specs.enums import InvoiceState
from rotessa.store import billing as billing_store
from rotessa.store import disputes as dispute_store
from rotessa.store.database import Database
from tests.cli_harness import a_completed_visit, an_issued_invoice, json_ok, run, seed
from tests.factories import a_visit

CLOCK = FrozenClock(datetime(2026, 4, 20, 18, 0, tzinfo=timezone.utc))
MONDAY = date(2026, 3, 2)
ISSUED_ON = date(2026, 3, 9)
AS_OF = date(2026, 4, 20)


@pytest.fixture
def invoice_number(database: Database, seeded: None) -> str:
    """An issued invoice for an hour of care: 24.00."""
    a_visit(database, CLOCK.now(), day_on=MONDAY, minutes=60)
    invoice = billing.build_invoice(
        database,
        CLOCK,
        funder_reference="FUN-001",
        period_start=MONDAY,
        period_end=MONDAY + timedelta(days=6),
        actor="billing",
    )
    billing.issue_invoice(
        database, CLOCK, number=invoice.number, actor="billing", issued_on=ISSUED_ON
    )
    return invoice.number


def invoice_of(database: Database, number: str):
    invoice = billing_store.find_invoice(database, number)
    assert invoice is not None
    return invoice


def due_of(database: Database, number: str) -> int:
    return billing_store.outstanding(database, invoice_of(database, number).id)


def ageing_total(database: Database, *, as_of: date = AS_OF) -> int:
    return sum(bucket.due_cents for bucket in money_reports.ageing(database, as_of=as_of))


def test_a_dispute_leaves_the_due_figure_and_stays_on_the_invoice(
    database: Database, invoice_number: str
) -> None:
    dispute = disputes.open_dispute(
        database,
        CLOCK,
        number=invoice_number,
        amount_cents=900,
        reason="three visits queried",
        actor="billing",
    )

    invoice = invoice_of(database, invoice_number)
    assert dispute.amount_cents == 900
    assert dispute.resolved_on is None
    assert invoice.total_cents == 2400
    assert invoice.credited_cents == 0
    assert due_of(database, invoice_number) == 1500
    assert ageing_total(database) == 1500
    assert counters(database)["rotessa_outstanding_cents"] == 1500


def test_a_dispute_cannot_be_larger_than_the_money_still_owed(
    database: Database, invoice_number: str
) -> None:
    disputes.open_dispute(
        database, CLOCK, number=invoice_number, amount_cents=900, reason="queried", actor="b"
    )

    with pytest.raises(Exception) as caught:
        disputes.open_dispute(
            database, CLOCK, number=invoice_number, amount_cents=1600, reason="too much", actor="b"
        )

    assert "larger than the amount owed" in str(caught.value)


def test_a_dispute_needs_a_reason_and_a_positive_amount(
    database: Database, invoice_number: str
) -> None:
    with pytest.raises(Exception) as no_reason:
        disputes.open_dispute(
            database, CLOCK, number=invoice_number, amount_cents=100, reason="  ", actor="b"
        )
    assert "needs a reason" in str(no_reason.value)

    with pytest.raises(Exception) as no_amount:
        disputes.open_dispute(
            database, CLOCK, number=invoice_number, amount_cents=0, reason="queried", actor="b"
        )
    assert "greater than zero" in str(no_amount.value)


def test_a_draft_invoice_cannot_be_disputed(database: Database, seeded: None) -> None:
    a_visit(database, CLOCK.now(), day_on=MONDAY, minutes=60)
    draft = billing.build_invoice(
        database,
        CLOCK,
        funder_reference="FUN-001",
        period_start=MONDAY,
        period_end=MONDAY + timedelta(days=6),
        actor="billing",
    )

    with pytest.raises(Exception) as caught:
        disputes.open_dispute(
            database, CLOCK, number=draft.number, amount_cents=100, reason="query", actor="b"
        )

    assert "is draft" in str(caught.value)


def test_a_full_dispute_does_not_make_the_invoice_paid(
    database: Database, invoice_number: str
) -> None:
    disputes.open_dispute(
        database, CLOCK, number=invoice_number, amount_cents=2400, reason="all queried", actor="b"
    )

    assert due_of(database, invoice_number) == 0
    assert invoice_of(database, invoice_number).state is InvoiceState.ISSUED
    assert counters(database)["rotessa_invoices_unpaid"] == 1


def test_paying_the_undisputed_part_leaves_the_query_open(
    database: Database, invoice_number: str
) -> None:
    disputes.open_dispute(
        database, CLOCK, number=invoice_number, amount_cents=900, reason="queried", actor="b"
    )
    payments.record_payment(
        database, CLOCK, number=invoice_number, amount_cents=1500, actor="billing"
    )

    invoice = invoice_of(database, invoice_number)
    assert due_of(database, invoice_number) == 0
    assert invoice.state is InvoiceState.PART_PAID
    assert billing_store.open_disputed(database, invoice.id) == 900


def test_a_payment_cannot_reach_into_disputed_money(
    database: Database, invoice_number: str
) -> None:
    disputes.open_dispute(
        database, CLOCK, number=invoice_number, amount_cents=900, reason="queried", actor="b"
    )

    with pytest.raises(Exception) as caught:
        payments.record_payment(
            database, CLOCK, number=invoice_number, amount_cents=1600, actor="billing"
        )

    assert "larger than the amount owed" in str(caught.value)


def test_accepting_a_dispute_credits_it_and_clears_the_due(
    database: Database, invoice_number: str
) -> None:
    dispute = disputes.open_dispute(
        database, CLOCK, number=invoice_number, amount_cents=900, reason="queried", actor="b"
    )

    invoice, settled = disputes.settle_dispute(
        database, CLOCK, dispute_id=dispute.id, outcome="accepted", actor="billing"
    )

    assert settled.outcome == "accepted"
    assert settled.resolved_on == CLOCK.today()
    assert invoice.credited_cents == 900
    assert invoice.total_cents == 2400
    assert due_of(database, invoice_number) == 1500
    assert billing_store.open_disputed(database, invoice.id) == 0
    assert payments.credits_for(database, invoice_number)[0].amount_cents == 900


def test_accepting_a_dispute_on_a_fully_disputed_invoice_is_allowed(
    database: Database, invoice_number: str
) -> None:
    dispute = disputes.open_dispute(
        database, CLOCK, number=invoice_number, amount_cents=2400, reason="all queried", actor="b"
    )

    invoice, _ = disputes.settle_dispute(
        database, CLOCK, dispute_id=dispute.id, outcome="accepted", actor="billing"
    )

    assert invoice.credited_cents == 2400
    assert due_of(database, invoice_number) == 0
    assert invoice.state is InvoiceState.PAID


def test_rejecting_a_dispute_puts_the_money_back_on_the_invoice(
    database: Database, invoice_number: str
) -> None:
    dispute = disputes.open_dispute(
        database, CLOCK, number=invoice_number, amount_cents=900, reason="queried", actor="b"
    )

    invoice, settled = disputes.settle_dispute(
        database,
        CLOCK,
        dispute_id=dispute.id,
        outcome="rejected",
        actor="billing",
        note="visits held",
    )

    assert settled.outcome == "rejected"
    assert settled.note == "visits held"
    assert invoice.credited_cents == 0
    assert due_of(database, invoice_number) == 2400
    assert ageing_total(database) == 2400


def test_a_settled_dispute_cannot_be_settled_twice(database: Database, invoice_number: str) -> None:
    dispute = disputes.open_dispute(
        database, CLOCK, number=invoice_number, amount_cents=900, reason="queried", actor="b"
    )
    disputes.settle_dispute(
        database, CLOCK, dispute_id=dispute.id, outcome="rejected", actor="billing"
    )

    with pytest.raises(Exception) as caught:
        disputes.settle_dispute(
            database, CLOCK, dispute_id=dispute.id, outcome="accepted", actor="billing"
        )

    assert "already settled" in str(caught.value)
    assert due_of(database, invoice_number) == 2400


def test_an_unknown_outcome_is_refused(database: Database, invoice_number: str) -> None:
    dispute = disputes.open_dispute(
        database, CLOCK, number=invoice_number, amount_cents=900, reason="queried", actor="b"
    )

    with pytest.raises(Exception) as caught:
        disputes.settle_dispute(
            database, CLOCK, dispute_id=dispute.id, outcome="maybe", actor="billing"
        )

    assert "accepted or rejected" in str(caught.value)


def test_every_dispute_on_an_invoice_is_listed_with_its_outcome(
    database: Database, invoice_number: str
) -> None:
    first = disputes.open_dispute(
        database, CLOCK, number=invoice_number, amount_cents=400, reason="late start", actor="b"
    )
    disputes.settle_dispute(
        database, CLOCK, dispute_id=first.id, outcome="accepted", actor="billing"
    )
    disputes.open_dispute(
        database, CLOCK, number=invoice_number, amount_cents=500, reason="no note", actor="b"
    )

    rows = disputes.disputes_for(database, invoice_number)

    assert sorted(row.amount_cents for row in rows) == [400, 500]
    assert sorted(row.outcome or "open" for row in rows) == ["accepted", "open"]
    assert dispute_store.open_total(database, invoice_of(database, invoice_number).id) == 500


def test_a_voided_invoice_owes_nothing_even_with_a_dispute_open(
    database: Database, invoice_number: str
) -> None:
    disputes.open_dispute(
        database, CLOCK, number=invoice_number, amount_cents=900, reason="queried", actor="b"
    )
    payments.void_invoice(database, CLOCK, number=invoice_number, actor="billing", reason="wrong")

    assert due_of(database, invoice_number) == 0
    assert ageing_total(database) == 0
    assert counters(database)["rotessa_outstanding_cents"] == 0


def test_the_statement_shows_the_query_without_moving_the_balance(
    database: Database, invoice_number: str
) -> None:
    disputes.open_dispute(
        database, CLOCK, number=invoice_number, amount_cents=900, reason="queried", actor="b"
    )

    account = statement.for_funder(
        database,
        funder_reference="FUN-001",
        start=MONDAY,
        end=date(2026, 4, 30),
    )

    assert account.in_query_cents == 900
    assert account.closing_cents == 2400
    assert account.credited_cents == 0


def test_a_settled_dispute_leaves_the_statement_query_figure(
    database: Database, invoice_number: str
) -> None:
    dispute = disputes.open_dispute(
        database, CLOCK, number=invoice_number, amount_cents=900, reason="queried", actor="b"
    )
    disputes.settle_dispute(
        database, CLOCK, dispute_id=dispute.id, outcome="rejected", actor="billing"
    )

    account = statement.for_funder(
        database,
        funder_reference="FUN-001",
        start=MONDAY,
        end=date(2026, 4, 30),
    )

    assert account.in_query_cents == 0
    assert account.closing_cents == 2400


def test_the_command_line_opens_settles_and_lists_a_dispute(
    database: Database, invoice_number: str, monkeypatch: pytest.MonkeyPatch, capsys
) -> None:
    monkeypatch.setenv("ROTESSA_DB", str(database.path))
    monkeypatch.setenv("ROTESSA_ACTOR", "coordinator")

    status = main(
        [
            "invoice",
            "dispute",
            invoice_number,
            "--amount",
            "9.00",
            "--reason",
            "three visits queried",
            "--json",
        ]
    )
    opened = capsys.readouterr().out
    assert status == 0
    assert json.loads(opened)["disputed_cents"] == 900
    dispute_id = json.loads(opened)["dispute"]["id"]

    status = main(["invoice", "settle", dispute_id, "--outcome", "accepted", "--json"])
    settled = capsys.readouterr().out
    assert status == 0
    assert json.loads(settled)["dispute"]["outcome"] == "accepted"

    status = main(["invoice", "disputes", invoice_number, "--json"])
    listed = capsys.readouterr().out
    assert status == 0
    assert [row["amount_cents"] for row in json.loads(listed)] == [900]


def test_every_report_agrees_with_the_rule_the_invoice_columns_state(
    database: Database, invoice_number: str
) -> None:
    """The one arithmetic, recomputed here from the invoice's own columns.

    A test that pins a number is only as right as the number was when it was
    written, and a wrong one holds the defect in place. So this recomputes the
    due figure from the invoice's own columns and the store's own rows, then
    insists every report that claims to know what is owed says the same thing.
    """
    payments.credit_invoice(
        database, CLOCK, number=invoice_number, amount_cents=300, reason="late start", actor="b"
    )
    payments.record_payment(
        database, CLOCK, number=invoice_number, amount_cents=700, actor="billing"
    )
    disputes.open_dispute(
        database, CLOCK, number=invoice_number, amount_cents=400, reason="queried", actor="b"
    )

    invoice = invoice_of(database, invoice_number)
    expected = max(
        0,
        invoice.total_cents
        - invoice.credited_cents
        - billing_store.open_disputed(database, invoice.id)
        - billing_store.paid_total(database, invoice.id),
    )

    assert expected == 1000
    assert billing_store.outstanding(database, invoice.id) == expected
    assert ageing_total(database) == expected
    assert counters(database)["rotessa_outstanding_cents"] == expected


# The disputes counted by age: the list is for working them, the bands are for
# seeing how much of the ledger is stuck.


def test_a_fresh_argument_lands_in_the_first_band(database: Database, invoice_number: str) -> None:
    disputes.open_dispute(
        database,
        CLOCK,
        number=invoice_number,
        amount_cents=900,
        reason="three visits queried",
        actor="billing",
        opened_on=date(2026, 4, 18),
    )

    bands = money_reports.dispute_ageing(database, as_of=AS_OF)

    assert [band.label for band in bands] == ["0-14 days", "15-30 days", "31-60 days", "61+ days"]
    assert bands[0].disputes == 1
    assert bands[0].held_cents == 900


def test_an_old_argument_lands_in_the_last_band(database: Database, invoice_number: str) -> None:
    disputes.open_dispute(
        database,
        CLOCK,
        number=invoice_number,
        amount_cents=500,
        reason="queried in February",
        actor="billing",
        opened_on=date(2026, 2, 1),
    )

    bands = money_reports.dispute_ageing(database, as_of=AS_OF)

    assert bands[-1].disputes == 1
    assert bands[-1].held_cents == 500
    assert sum(band.held_cents for band in bands) == 500


def test_a_settled_argument_is_not_counted(database: Database, invoice_number: str) -> None:
    dispute = disputes.open_dispute(
        database,
        CLOCK,
        number=invoice_number,
        amount_cents=400,
        reason="queried",
        actor="billing",
        opened_on=date(2026, 3, 10),
    )
    disputes.settle_dispute(
        database,
        CLOCK,
        dispute_id=dispute.id,
        outcome="accepted",
        actor="billing",
        resolved_on=date(2026, 3, 20),
    )

    bands = money_reports.dispute_ageing(database, as_of=AS_OF)

    assert sum(band.disputes for band in bands) == 0


def test_another_funder_is_not_counted(database: Database, invoice_number: str) -> None:
    disputes.open_dispute(
        database,
        CLOCK,
        number=invoice_number,
        amount_cents=300,
        reason="queried",
        actor="billing",
        opened_on=date(2026, 4, 1),
    )

    bands = money_reports.dispute_ageing(database, as_of=AS_OF, funder_reference="FUN-999")

    assert sum(band.held_cents for band in bands) == 0


def test_the_command_reports_the_bands_and_the_money_held(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)
    a_completed_visit(capsys)
    number = an_issued_invoice(capsys)
    run(capsys, "invoice", "dispute", number, "--amount", "6.00", "--reason", "queried")

    report = json_ok(capsys, "report", "dispute-ageing")

    assert [band["band"] for band in report] == [
        "0-14 days",
        "15-30 days",
        "31-60 days",
        "61+ days",
    ]
    assert sum(band["held_cents"] for band in report) == 600


def test_the_bands_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)
    a_completed_visit(capsys)
    number = an_issued_invoice(capsys)
    run(capsys, "invoice", "dispute", number, "--amount", "6.00", "--reason", "queried")

    status, out, _ = run(capsys, "report", "dispute-ageing", "--csv")

    rows = [line.split(",") for line in out.strip().splitlines()]
    assert status == 0
    assert rows[0] == ["band", "disputes", "held"]
    assert all(len(row) == 3 for row in rows)
    assert sum(int(row[1]) for row in rows[1:]) == 1


def test_the_held_money_can_be_added_up_per_funder(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)
    a_completed_visit(capsys)
    number = an_issued_invoice(capsys)
    run(capsys, "invoice", "dispute", number, "--amount", "6.00", "--reason", "queried")

    rows = json_ok(capsys, "report", "dispute-ageing", "--by-funder")

    assert len(rows) == 1
    assert rows[0]["funder"] == "FUN-001"
    assert rows[0]["amount_cents"] == 600


def test_the_funder_totals_for_disputes_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)
    a_completed_visit(capsys)
    number = an_issued_invoice(capsys)
    run(capsys, "invoice", "dispute", number, "--amount", "6.00", "--reason", "queried")

    status, out, _ = run(capsys, "report", "dispute-ageing", "--by-funder", "--csv")

    rows = [line.split(",") for line in out.strip().splitlines()]
    assert status == 0
    assert rows[0] == ["funder", "invoices", "amount"]
    assert rows[1] == ["FUN-001", "1", "6.00"]


def test_the_funder_totals_match_the_bands(database: Database, invoice_number: str) -> None:
    disputes.open_dispute(
        database,
        CLOCK,
        number=invoice_number,
        amount_cents=700,
        reason="queried",
        actor="billing",
        opened_on=date(2026, 4, 10),
    )

    bands = money_reports.dispute_ageing(database, as_of=AS_OF)
    funders = money_views.disputes_by_funder(database, as_of=AS_OF)

    assert sum(band.held_cents for band in bands) == sum(row.amount_cents for row in funders)


def test_the_held_money_can_be_grouped_by_the_month_it_was_opened(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)
    a_completed_visit(capsys)
    number = an_issued_invoice(capsys)
    run(capsys, "invoice", "dispute", number, "--amount", "6.00", "--reason", "queried")

    rows = json_ok(capsys, "report", "dispute-ageing", "--by-month")

    assert len(rows) == 1
    assert rows[0]["amount_cents"] == 600


def test_the_dispute_months_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)
    a_completed_visit(capsys)
    number = an_issued_invoice(capsys)
    run(capsys, "invoice", "dispute", number, "--amount", "6.00", "--reason", "queried")

    status, out, _ = run(capsys, "report", "dispute-ageing", "--by-month", "--csv")

    rows = [line.split(",") for line in out.strip().splitlines()]
    assert status == 0
    assert rows[0] == ["month", "lines", "amount"]
    assert rows[1][2] == "6.00"
