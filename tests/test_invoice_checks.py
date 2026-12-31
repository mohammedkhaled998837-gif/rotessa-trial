"""Invoice evidence and the difference between a real exception and a valid split."""

from __future__ import annotations

from datetime import date, datetime, timezone

from rotessa.cli.render.billing import invoice_payload, invoice_text
from rotessa.clock import FrozenClock
from rotessa.domain import (
    billing,
    carer_hours_gap,
    compliance,
    invoice_line_amount_mismatch,
    invoice_line_minutes_over_total,
    invoice_line_over_pause,
    invoice_zero_lines,
    pay_line_rate_mismatch,
    payments,
    payroll,
    rate_drift,
    rates,
    reports,
    unfunded_cost,
    visit_duration_mismatch,
    visits,
)
from rotessa.store import billing as bills
from rotessa.store import parties, pricing
from rotessa.store.database import Database
from rotessa.store.records import Invoice
from tests.factories import FUNDER_ID, Window, a_visit, seed_desk
from tests.test_invoice_line_over_pause import a_pause

CLOCK = FrozenClock(datetime(2027, 1, 2, 9, tzinfo=timezone.utc))
FEB = FrozenClock(datetime(2027, 2, 10, 9, tzinfo=timezone.utc))
START, END = date(2026, 12, 1), date(2026, 12, 31)
WINDOW: Window = {"start": START, "end": END}
RISE = date(2026, 12, 16)


def issue(database: Database, start: date = START, end: date = END) -> Invoice:
    draft = billing.build_invoice(
        database,
        CLOCK,
        funder_reference="FUN-001",
        period_start=start,
        period_end=end,
        actor="office",
    )
    return billing.issue_invoice(database, CLOCK, number=draft.number, actor="office")


def december(database: Database) -> str:
    seed_desk(database, CLOCK.now(), cap=300)
    rates.schedule_funder_rate(
        database,
        CLOCK,
        funder=parties.get_funder(database, FUNDER_ID),
        effective_from=RISE,
        hourly_rate_cents=2550,
        actor="office",
    )
    for day, minutes in [
        (1, 300),
        (3, 85),
        (8, 300),
        (15, 60),
        (16, 240),
        (17, 45),
        (21, 105),
        (28, 225),
    ]:
        a_visit(database, CLOCK.now(), day_on=START.replace(day=day), minutes=minutes)
    return a_visit(database, CLOCK.now(), day_on=START.replace(day=29), minutes=50).id


def test_lines_have_one_rate_and_only_funded_minutes_are_billed(database: Database) -> None:
    december(database)
    a_pause(database, starts_on=START.replace(day=24), ends_on=START.replace(day=27))
    invoice = issue(database)
    lines = bills.lines_for(database, invoice.id)
    assert [
        (line.minutes, line.rate_cents, line.amount_cents) for line in lines if line.funded
    ] == [
        (660, 2400, 26400),
        (620, 2550, 26350),
    ]
    assert [
        (line.minutes, line.rate_cents, line.amount_cents) for line in lines if not line.funded
    ] == [
        (85, 2400, 0),
        (45, 2550, 0),
    ]
    assert (invoice.minutes_billed, invoice.total_cents) == (1280, 52750)
    text = " ".join(
        invoice_text(invoice, lines, [], terms=pricing.for_invoice(database, invoice.id)).split()
    )
    assert "660 min at 24.00 per hour 264.00" in text
    assert "620 min at 25.50 per hour 263.50" in text
    assert not invoice_line_amount_mismatch.invoice_line_amount_mismatch(database, **WINDOW).rows
    assert not invoice_line_minutes_over_total.invoice_line_minutes_over_total(
        database, **WINDOW
    ).rows
    assert not invoice_line_over_pause.invoice_line_over_pause(database, **WINDOW).rows
    assert not rate_drift.rate_drift(database, **WINDOW).rows
    assert not invoice_zero_lines.invoice_zero_lines(database).rows
    cost = unfunded_cost.unfunded_cost(database, **WINDOW)
    assert (cost.minutes, cost.value_cents, cost.clients[0].invoices) == (130, 5313, 1)


def test_checks_keep_real_discrepancies(database: Database) -> None:
    december(database)
    invoice = issue(database)
    database.execute("UPDATE invoices SET minutes_billed=1279 WHERE id=?", (invoice.id,))
    database.execute("UPDATE invoice_lines SET amount_cents=amount_cents+1 WHERE rate_cents=2550")
    a_pause(database, starts_on=RISE, ends_on=RISE)
    amounts = invoice_line_amount_mismatch.invoice_line_amount_mismatch(database, **WINDOW)
    assert [r.expected_cents for r in amounts.rows] == [26350, 0]
    assert amounts.over_cents == 2
    assert rate_drift.rate_drift(database, **WINDOW).billed_cents == 52751
    minutes = invoice_line_minutes_over_total.invoice_line_minutes_over_total(database, **WINDOW)
    assert minutes.excess_minutes == 1
    paused = invoice_line_over_pause.invoice_line_over_pause(database, **WINDOW)
    assert (paused.lines, paused.minutes) == (1, 240)


def test_rebuild_reserves_january_and_reports_the_other_number(database: Database) -> None:
    visit = december(database)
    assert compliance.summarise(database, **WINDOW).unfunded_minutes == 130
    first = issue(database)
    jan = date(2027, 1, 1)
    a_visit(database, CLOCK.now(), day_on=jan, minutes=60)
    other = issue(database, jan, jan)
    assert other.minutes_billed == 25
    payments.void_invoice(database, FEB, number=first.number, actor="office", reason="sheet")
    assert compliance.summarise(database, **WINDOW).unfunded_minutes == 130
    visits.correct_minutes(
        database, FEB, visit_id=visit, minutes=60, actor="office", reason="sheet"
    )
    rebuilt = billing.build_invoice(
        database,
        FEB,
        funder_reference="FUN-001",
        period_start=START,
        period_end=END,
        actor="office",
    )
    lines = bills.lines_for(database, rebuilt.id)
    terms = pricing.for_invoice(database, rebuilt.id)
    assert rebuilt.minutes_billed == 1280
    assert sum(line.minutes for line in lines if not line.funded) == 140
    notice = invoice_payload(rebuilt, lines, [], terms=terms)["pricing_notice"]
    assert other.number in notice and "25 funded" in notice and "10 minutes unfunded" in notice
    assert notice in invoice_text(rebuilt, lines, [], terms=terms)
    assert compliance.summarise(database, **WINDOW).unfunded_minutes == 130


def test_daily_pay_checks_detect_one_cent_even_with_a_raise(database: Database) -> None:
    seed_desk(database, CLOCK.now())
    payroll.schedule_rate(
        database,
        CLOCK,
        carer_reference="CAR-001",
        effective_from=RISE,
        pay_rate_cents=1650,
        actor="office",
    )
    a_visit(database, CLOCK.now(), day_on=START, minutes=375)
    a_visit(database, CLOCK.now(), day_on=RISE, minutes=60)
    lines = payroll.run_pay(database, CLOCK, period_start=START, period_end=END, actor="office")
    assert lines[0].amount_cents == 11025
    assert not pay_line_rate_mismatch.pay_line_rate_mismatch(database, **WINDOW).rows
    database.execute("UPDATE pay_lines SET amount_cents=11024")
    assert pay_line_rate_mismatch.pay_line_rate_mismatch(database, **WINDOW).short_cents == 1


def test_window_may_allow_more_time_than_the_booking(database: Database) -> None:
    seed_desk(database, CLOCK.now())
    a_visit(database, CLOCK.now(), day_on=START)
    database.execute("UPDATE visits SET window_end_minute=660")
    assert not visit_duration_mismatch.visit_duration_mismatch(database, **WINDOW).rows
    database.execute("UPDATE visits SET window_end_minute=570")
    assert (
        visit_duration_mismatch.visit_duration_mismatch(database, **WINDOW).rows[0].difference == 30
    )


def test_line_rounds_once_across_delivery_days(database: Database) -> None:
    seed_desk(database, CLOCK.now())
    rates.schedule_funder_rate(
        database,
        CLOCK,
        funder=parties.get_funder(database, FUNDER_ID),
        effective_from=RISE,
        hourly_rate_cents=2550,
        actor="office",
    )
    for day in (16, 17):
        a_visit(database, CLOCK.now(), day_on=RISE.replace(day=day), minutes=45)
    assert issue(database).total_cents == 3825
    assert not invoice_line_amount_mismatch.invoice_line_amount_mismatch(database, **WINDOW).rows


def test_contract_hours_use_the_same_days_in_both_reports(database: Database) -> None:
    seed_desk(database, datetime(2026, 11, 27, tzinfo=timezone.utc))
    for first, minutes in [(START, 3986), (END.replace(day=29), 386)]:
        utilisation = reports.utilisation(database, start=first, end=END)
        gap = carer_hours_gap.carer_hours_gap(database, start=first, end=END)
        assert utilisation[0].contracted_minutes == gap.rows[0].contracted_minutes == minutes


def test_legacy_daily_rounding_needs_matching_evidence(database: Database) -> None:
    seed_desk(database, CLOCK.now())
    rates.schedule_funder_rate(
        database,
        CLOCK,
        funder=parties.get_funder(database, FUNDER_ID),
        effective_from=RISE,
        hourly_rate_cents=2550,
        actor="office",
    )
    for day in (16, 17):
        a_visit(database, CLOCK.now(), day_on=RISE.replace(day=day), minutes=45)
    issue(database)
    # The old builder rounded each day's 19.125 to 19.13, then displayed
    # the effective hourly rate of 38.26 * 60 / 90, rounded to 25.51.
    database.execute("DELETE FROM invoice_visits")
    database.execute("UPDATE invoice_pricing SET by_rate = 0")
    database.execute("UPDATE invoice_lines SET amount_cents = 3826, rate_cents = 2551")
    assert not invoice_line_amount_mismatch.invoice_line_amount_mismatch(database, **WINDOW).rows
    assert not rate_drift.rate_drift(database, **WINDOW).rows
    database.execute("UPDATE invoice_lines SET amount_cents = 3827")
    mismatch = invoice_line_amount_mismatch.invoice_line_amount_mismatch(database, **WINDOW)
    assert mismatch.over_cents == 1
    assert rate_drift.rate_drift(database, **WINDOW).billed_cents == 3827


def test_pause_counts_only_funded_minutes_on_new_and_legacy_invoices(database: Database) -> None:
    seed_desk(database, CLOCK.now(), cap=300)
    for day, minutes in [(1, 285), (2, 60), (3, 60)]:
        a_visit(database, CLOCK.now(), day_on=START.replace(day=day), minutes=minutes)
    issue(database)
    for day in (2, 3):
        paused = START.replace(day=day)
        a_pause(database, starts_on=paused, ends_on=paused)
    check = invoice_line_over_pause.invoice_line_over_pause
    assert [r.minutes for r in check(database, **WINDOW).rows] == [15]
    database.execute("DELETE FROM invoice_visits")
    database.execute("UPDATE invoice_pricing SET by_rate = 0")
    assert [r.minutes for r in check(database, **WINDOW).rows] == [15]
