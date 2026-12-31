"""Check each client-week after every legal ordering of two invoice corrections."""

from __future__ import annotations

from dataclasses import replace
from datetime import date, datetime, timezone
from itertools import permutations

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import billing, payments, visits
from rotessa.store import parties
from rotessa.store.database import Database
from rotessa.store.records import Invoice
from tests.factories import a_visit, seed_desk

CLOCK = FrozenClock(datetime(2027, 2, 10, 9, tzinfo=timezone.utc))
DEC = date(2026, 12, 29)
JAN = date(2027, 1, 1)
DAYS = {"d": DEC, "j": JAN}


def issue(database: Database, day: date) -> Invoice:
    draft = billing.build_invoice(
        database,
        CLOCK,
        funder_reference="FUN-001",
        period_start=day,
        period_end=day,
        actor="office",
    )
    return billing.issue_invoice(database, CLOCK, number=draft.number, actor="office")


def check_cap(database: Database) -> None:
    # Each test bill spans one day. Derive its week from the header independently
    # of the allocation records used by the builder.
    totals: dict[tuple[str, int, int], int] = {}
    for row in database.query_all(
        """SELECT l.client_reference, i.period_start, l.minutes FROM invoices i
           JOIN invoice_lines l ON l.invoice_id = i.id WHERE i.state <> 'void' AND l.funded"""
    ):
        year, week, _ = date.fromisoformat(row["period_start"]).isocalendar()
        key = row["client_reference"], year, week
        totals[key] = totals.get(key, 0) + row["minutes"]
        assert totals[key] <= 300


# All twenty interleavings of void, correct and build for two adjacent periods.
ORDERS = [
    order
    for order in permutations(("vd", "cd", "bd", "vj", "cj", "bj"))
    if all(order.index("v" + m) < order.index("c" + m) < order.index("b" + m) for m in DAYS)
]


@pytest.mark.parametrize("initial", ["dj", "jd"])
@pytest.mark.parametrize("order", ORDERS)
def test_cap_for_every_live_order(database: Database, initial: str, order: tuple[str, ...]) -> None:
    first, _ = seed_desk(database, CLOCK.now(), cap=300)
    other = replace(first, id="cli_2", reference="CLI-0002", name="Ben Cole")
    parties.insert_client(database, other)
    care = {}
    for month, day in DAYS.items():
        care[month] = a_visit(
            database, CLOCK.now(), day_on=day, minutes=275 if month == "d" else 60
        )
        a_visit(database, CLOCK.now(), day_on=day, client_id=other.id, minutes=180)
    bills = {}
    for month in initial:
        bills[month] = issue(database, DAYS[month])
        check_cap(database)
    for step in order:
        action, month = step[0], step[1]
        if action == "v":
            payments.void_invoice(
                database, CLOCK, number=bills[month].number, actor="office", reason="signed sheet"
            )
        elif action == "c":
            visits.correct_minutes(
                database,
                CLOCK,
                visit_id=care[month].id,
                minutes=285 if month == "d" else 50,
                reason="signed sheet",
                actor="office",
            )
        else:
            bills[month] = issue(database, DAYS[month])
        check_cap(database)
    totals = database.query_all(
        """SELECT l.client_reference, sum(l.minutes), sum(l.funded * l.minutes)
           FROM invoice_lines l JOIN invoices i ON i.id = l.invoice_id
           WHERE i.state <> 'void' GROUP BY l.client_reference ORDER BY l.client_reference"""
    )
    assert [tuple(row) for row in totals] == [("CLI-0001", 335, 300), ("CLI-0002", 360, 300)]
