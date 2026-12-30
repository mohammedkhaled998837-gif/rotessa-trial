"""Which active clients nobody has been to see for a while.

A client whose visits quietly stopped disappears from every delivered-care report, so the
tests pin the clients that must still be named and the ones that must not be.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import client_silence
from rotessa.errors import InputError
from rotessa.specs.enums import ClientStatus, VisitState
from rotessa.store import parties as client_store
from rotessa.store.database import Database
from rotessa.store.records import Client
from tests.cli_harness import json_ok, run, seed
from tests.factories import CLIENT_ID, FUNDER_ID, a_visit

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))


def another_client(database: Database, *, reference: str) -> Client:
    """A second active client on the same funder."""
    client = Client(
        id=f"cli_{reference}",
        reference=reference,
        name="Sam Okafor",
        funder_id=FUNDER_ID,
        address_line1="9 Mill Lane",
        city="Leeds",
        postcode="LS2 8QT",
        telephone=None,
        risk_flags="",
        status=ClientStatus.ACTIVE,
        created_at=CLOCK.now(),
        updated_at=CLOCK.now(),
    )
    client_store.insert_client(database, client)
    return client


def test_a_client_left_alone_is_named(database: Database, seeded: None) -> None:
    a_visit(database, CLOCK.now(), day_on=date(2026, 2, 1), state=VisitState.COMPLETED)

    rows = client_silence.client_silence(database, as_of=date(2026, 3, 16), days=21)

    assert [(row.client_reference, row.days_since) for row in rows] == [("CLI-0001", 43)]


def test_a_client_seen_recently_is_not(database: Database, seeded: None) -> None:
    a_visit(database, CLOCK.now(), day_on=date(2026, 3, 10), state=VisitState.COMPLETED)

    rows = client_silence.client_silence(database, as_of=date(2026, 3, 16), days=21)

    assert rows == []


def test_a_client_nobody_has_visited_comes_last(database: Database, seeded: None) -> None:
    a_visit(database, CLOCK.now(), day_on=date(2026, 1, 5), state=VisitState.COMPLETED)
    another_client(database, reference="CLI-0002")

    rows = client_silence.client_silence(database, as_of=date(2026, 3, 16), days=21)

    assert [row.client_reference for row in rows] == ["CLI-0001", "CLI-0002"]
    assert rows[1].last_visit_on is None
    assert rows[1].never_visited


def test_a_closed_client_is_not_judged(database: Database, seeded: None) -> None:
    a_visit(database, CLOCK.now(), day_on=date(2026, 1, 5), state=VisitState.COMPLETED)
    client_store.update_client(database, CLIENT_ID, {"status": str(ClientStatus.CLOSED)})

    rows = client_silence.client_silence(database, as_of=date(2026, 3, 16), days=21)

    assert rows == []


def test_a_negative_window_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        client_silence.client_silence(database, as_of=date(2026, 3, 16), days=-1)


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(capsys, "report", "client-silence", "--as-of", "2026-03-16")

    assert [(row["client"], row["last_visit"], row["days_since"]) for row in rows] == [
        ("CLI-0001", None, None)
    ]


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(capsys, "report", "client-silence", "--as-of", "2026-03-16", "--csv")

    assert status == 0
    assert out.splitlines()[0] == "client,name,last_visit,days_since"
    assert out.splitlines()[1].startswith("CLI-0001,Ada Mensah,,")
