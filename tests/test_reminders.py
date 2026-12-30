"""Chasing an unpaid invoice: what can be chased, and how often.

The rules are about money that is actually owed, so the tests walk the states
that are not owed and the two ways a day can be double-chased.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import billing, payments, reminders
from rotessa.errors import DuplicateError, InputError, RuleError
from rotessa.specs.enums import PaymentMethod, ReminderChannel, VisitState
from rotessa.store import billing as billing_store
from rotessa.store.database import Database
from tests.factories import a_visit, seed_desk

CLOCK = FrozenClock(datetime(2026, 3, 16, 9, 0, tzinfo=timezone.utc))
MONDAY = date(2026, 3, 2)


@pytest.fixture
def desk(database: Database) -> Database:
    seed_desk(database, CLOCK.now())
    return database


def issued(database: Database) -> str:
    """One completed visit, one invoice for it, issued on the Monday."""
    a_visit(database, CLOCK.now(), day_on=MONDAY, state=VisitState.COMPLETED)
    invoice = billing.build_invoice(
        database,
        CLOCK,
        funder_reference="FUN-001",
        period_start=MONDAY,
        period_end=MONDAY,
        actor="billing",
    )
    billing.issue_invoice(database, CLOCK, number=invoice.number, actor="billing", issued_on=MONDAY)
    return invoice.number


def test_a_reminder_is_recorded_on_an_issued_invoice(desk: Database) -> None:
    number = issued(desk)

    reminder = reminders.remind(
        desk, CLOCK, number=number, channel=ReminderChannel.EMAIL, sent_on=MONDAY, actor="billing"
    )

    assert reminder.sent_on == MONDAY
    assert reminder.channel is ReminderChannel.EMAIL


def test_a_draft_invoice_cannot_be_chased(desk: Database) -> None:
    a_visit(desk, CLOCK.now(), day_on=MONDAY, state=VisitState.COMPLETED)
    invoice = billing.build_invoice(
        desk,
        CLOCK,
        funder_reference="FUN-001",
        period_start=MONDAY,
        period_end=MONDAY,
        actor="billing",
    )

    with pytest.raises(RuleError) as caught:
        reminders.remind(
            desk, CLOCK, number=invoice.number, channel=ReminderChannel.EMAIL, actor="billing"
        )

    assert "nothing to chase" in str(caught.value)


def test_a_paid_invoice_cannot_be_chased(desk: Database) -> None:
    number = issued(desk)
    invoice = billing_store.find_invoice(desk, number)
    assert invoice is not None
    payments.record_payment(
        desk,
        CLOCK,
        number=number,
        amount_cents=billing_store.outstanding(desk, invoice.id),
        method=PaymentMethod.BANK_TRANSFER,
        actor="billing",
    )

    with pytest.raises(RuleError) as caught:
        reminders.remind(desk, CLOCK, number=number, channel=ReminderChannel.POST, actor="billing")

    assert "nothing to chase" in str(caught.value)


def test_the_same_invoice_cannot_be_chased_twice_in_one_day(desk: Database) -> None:
    number = issued(desk)
    reminders.remind(
        desk, CLOCK, number=number, channel=ReminderChannel.EMAIL, sent_on=MONDAY, actor="billing"
    )

    with pytest.raises(DuplicateError) as caught:
        reminders.remind(
            desk,
            CLOCK,
            number=number,
            channel=ReminderChannel.PHONE,
            sent_on=MONDAY,
            actor="billing",
        )

    assert "already chased" in str(caught.value)


def test_a_later_day_is_a_second_letter(desk: Database) -> None:
    number = issued(desk)
    reminders.remind(
        desk, CLOCK, number=number, channel=ReminderChannel.EMAIL, sent_on=MONDAY, actor="billing"
    )

    second = reminders.remind(
        desk,
        CLOCK,
        number=number,
        channel=ReminderChannel.POST,
        sent_on=MONDAY.replace(day=9),
        actor="billing",
    )

    assert second.sent_on == date(2026, 3, 9)


def test_a_reminder_cannot_predate_the_invoice(desk: Database) -> None:
    number = issued(desk)

    with pytest.raises(InputError) as caught:
        reminders.remind(
            desk,
            CLOCK,
            number=number,
            channel=ReminderChannel.EMAIL,
            sent_on=date(2026, 2, 1),
            actor="billing",
        )

    assert "before the invoice was issued" in str(caught.value)


def test_an_unknown_invoice_number_is_refused(desk: Database) -> None:
    with pytest.raises(InputError) as caught:
        reminders.remind(
            desk, CLOCK, number="INV-2026-09999", channel=ReminderChannel.EMAIL, actor="billing"
        )

    assert "no invoice with that number" in str(caught.value)


def test_the_reminders_an_invoice_has_had_can_be_listed(
    database: Database, seeded: None, monkeypatch: pytest.MonkeyPatch, capsys
) -> None:
    """A chase is a fact about an invoice, so it can be read back."""
    import json

    from rotessa.cli.main import main
    from tests.factories import a_visit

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
        database,
        CLOCK,
        number=invoice.number,
        actor="billing",
        issued_on=MONDAY + timedelta(days=7),
    )
    reminders.remind(
        database,
        CLOCK,
        number=invoice.number,
        channel=ReminderChannel.EMAIL,
        actor="billing",
        note="first chase",
    )
    monkeypatch.setenv("ROTESSA_DB", str(database.path))
    monkeypatch.setenv("ROTESSA_ACTOR", "coordinator")

    status = main(["invoice", "reminders", invoice.number, "--json"])
    body = json.loads(capsys.readouterr().out)

    assert status == 0
    assert [row["note"] for row in body] == ["first chase"]
