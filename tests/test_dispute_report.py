"""The list of arguments nobody has answered yet.

A disputed invoice leaves the ageing report, which is right for the money and
wrong for the work: without a list of its own, the argument sits there until
somebody remembers it. These tests hold the order, the age, and the fact that a
settled dispute drops out.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import billing, disputes, money_reports
from rotessa.store.database import Database
from tests.factories import a_visit

CLOCK = FrozenClock(datetime(2026, 4, 20, 18, 0, tzinfo=timezone.utc))
MONDAY = date(2026, 3, 2)


@pytest.fixture
def invoice_number(database: Database, seeded: None) -> str:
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
        database, CLOCK, number=invoice.number, actor="billing", issued_on=date(2026, 3, 9)
    )
    return invoice.number


def test_an_open_dispute_appears_with_its_age(database: Database, invoice_number: str) -> None:
    disputes.open_dispute(
        database,
        CLOCK,
        number=invoice_number,
        amount_cents=900,
        reason="three visits queried",
        actor="b",
        opened_on=date(2026, 4, 1),
    )

    rows = money_reports.open_disputes(database, as_of=date(2026, 4, 20))

    assert len(rows) == 1
    assert rows[0].invoice_number == invoice_number
    assert rows[0].funder_reference == "FUN-001"
    assert rows[0].amount_cents == 900
    assert rows[0].days_open == 19
    assert rows[0].reason == "three visits queried"


def test_a_settled_dispute_leaves_the_list(database: Database, invoice_number: str) -> None:
    dispute = disputes.open_dispute(
        database, CLOCK, number=invoice_number, amount_cents=900, reason="queried", actor="b"
    )
    disputes.settle_dispute(
        database, CLOCK, dispute_id=dispute.id, outcome="rejected", actor="billing"
    )

    assert money_reports.open_disputes(database, as_of=date(2026, 4, 20)) == []


def test_the_oldest_argument_is_first(database: Database, invoice_number: str) -> None:
    disputes.open_dispute(
        database,
        CLOCK,
        number=invoice_number,
        amount_cents=100,
        reason="newer",
        actor="b",
        opened_on=date(2026, 4, 10),
    )
    disputes.open_dispute(
        database,
        CLOCK,
        number=invoice_number,
        amount_cents=200,
        reason="older",
        actor="b",
        opened_on=date(2026, 3, 20),
    )

    rows = money_reports.open_disputes(database, as_of=date(2026, 4, 20))

    assert [row.reason for row in rows] == ["older", "newer"]
    assert [row.days_open for row in rows] == [31, 10]


def test_the_command_line_lists_open_disputes(
    database: Database, invoice_number: str, monkeypatch: pytest.MonkeyPatch, capsys
) -> None:
    import json

    from rotessa.cli.main import main

    monkeypatch.setenv("ROTESSA_DB", str(database.path))
    monkeypatch.setenv("ROTESSA_ACTOR", "coordinator")
    disputes.open_dispute(
        database, CLOCK, number=invoice_number, amount_cents=900, reason="queried", actor="b"
    )

    status = main(["report", "disputes", "--as-of", "2026-04-20", "--json"])
    body = capsys.readouterr().out

    assert status == 1
    rows = json.loads(body)
    assert [row["amount_cents"] for row in rows] == [900]
    assert rows[0]["days_open"] == 0


def test_the_report_can_be_narrowed_to_one_funder(
    database: Database, invoice_number: str, monkeypatch: pytest.MonkeyPatch, capsys
) -> None:
    import json

    from rotessa.cli.main import main

    monkeypatch.setenv("ROTESSA_DB", str(database.path))
    monkeypatch.setenv("ROTESSA_ACTOR", "coordinator")
    disputes.open_dispute(
        database, CLOCK, number=invoice_number, amount_cents=900, reason="queried", actor="b"
    )

    found = main(["report", "disputes", "--as-of", "2026-04-20", "--funder", "FUN-001", "--json"])
    rows = json.loads(capsys.readouterr().out)
    missing = main(["report", "disputes", "--as-of", "2026-04-20", "--funder", "FUN-999", "--json"])
    none = json.loads(capsys.readouterr().out)

    assert found == 1
    assert [row["amount_cents"] for row in rows] == [900]
    assert missing == 0
    assert none == []
