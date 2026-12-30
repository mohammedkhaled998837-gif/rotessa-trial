"""Dates reach SQLite as the text the columns hold, on every supported Python.

Python 3.12 deprecated sqlite3's own date and datetime adapters, and a suite that turns warnings
into errors fails on every query that passes one. The store registers its own, so the conversion
is the same on 3.10, 3.11 and 3.12 and nothing warns.
"""

from __future__ import annotations

import sqlite3
import warnings
from contextlib import closing
from datetime import date, datetime, timezone

from rotessa.clock import FrozenClock
from rotessa.specs.enums import InvoiceState
from rotessa.store import billing as billing_store
from rotessa.store.database import Database
from rotessa.store.records import Invoice
from tests.factories import FUNDER_ID

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))


def test_a_date_parameter_is_text_not_an_object(database: Database) -> None:
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        rows = database.query_all("SELECT ? AS value", (date(2026, 3, 1),))

    assert rows[0]["value"] == "2026-03-01"


def test_a_datetime_parameter_is_the_instant_the_store_writes(database: Database) -> None:
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        rows = database.query_all(
            "SELECT ? AS value", (datetime(2026, 3, 1, 9, 30, tzinfo=timezone.utc),)
        )

    assert rows[0]["value"] == "2026-03-01T09:30:00Z"


def test_a_window_passed_as_dates_still_finds_its_rows(database: Database, seeded: None) -> None:
    """The report that broke on 3.12: a window of dates against a text column."""
    billing_store.insert_invoice(
        database,
        Invoice(
            id="inv_z",
            number="INV-Z1",
            funder_id=FUNDER_ID,
            period_start=date(2026, 3, 1),
            period_end=date(2026, 3, 14),
            state=InvoiceState.ISSUED,
            issued_on=date(2026, 3, 15),
            due_on=date(2026, 3, 29),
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

    with warnings.catch_warnings():
        warnings.simplefilter("error")
        rows = database.query_all(
            "SELECT number FROM invoices WHERE period_start BETWEEN ? AND ?",
            (date(2026, 3, 1), date(2026, 3, 31)),
        )

    assert [str(row["number"]) for row in rows] == ["INV-Z1"]


def test_the_conversion_is_the_stores_and_not_the_libraries() -> None:
    """sqlite3's own adapter writes ``+00:00``; the store writes the instant it stores."""
    with closing(sqlite3.connect(":memory:")) as connection:
        written = connection.execute(
            "SELECT ?", (datetime(2026, 3, 1, 9, 30, tzinfo=timezone.utc),)
        ).fetchone()[0]

    assert written == "2026-03-01T09:30:00Z"


def test_a_naive_datetime_is_still_an_instant(database: Database) -> None:
    """A naive datetime is read as the machine's zone, the way the old adapter did."""
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        # A naive datetime on purpose: it is the case the old adapter read as local time.
        rows = database.query_all(
            "SELECT ? AS value",
            (datetime(2026, 3, 1, 9, 30),),  # noqa: DTZ001
        )

    assert str(rows[0]["value"]).endswith("Z")


def test_the_pinned_python_is_the_floor_the_repo_supports() -> None:
    import sys

    assert sys.version_info >= (3, 10)
