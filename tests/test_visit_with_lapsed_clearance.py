"""Visits delivered on a clearance that had expired."""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import visit_with_lapsed_clearance
from rotessa.errors import InputError
from rotessa.specs.enums import CredentialKind, VisitState
from rotessa.store import credentials as credential_store
from rotessa.store.database import Database
from rotessa.store.records import CarerCredential
from tests.cli_harness import json_ok, run, seed
from tests.factories import CARER_ID, Window, a_visit

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))
WINDOW: Window = {"start": date(2026, 1, 1), "end": date(2026, 1, 31)}


def a_clearance(
    database: Database,
    *,
    credential_id: str,
    issued_on: date,
    expires_on: date | None,
) -> None:
    """One DBS certificate for the seeded carer."""
    credential_store.insert(
        database,
        CarerCredential(
            id=credential_id,
            carer_id=CARER_ID,
            kind=CredentialKind.DBS,
            reference="DBS-1",
            issued_on=issued_on,
            expires_on=expires_on,
            note="",
            created_at=CLOCK.now(),
            created_by="office",
        ),
    )


def test_a_visit_after_the_expiry_is_listed(database: Database, seeded: None) -> None:
    a_clearance(
        database,
        credential_id="cred_1",
        issued_on=date(2023, 1, 10),
        expires_on=date(2026, 1, 5),
    )
    a_visit(database, CLOCK.now(), day_on=date(2026, 1, 9), state=VisitState.COMPLETED)

    report = visit_with_lapsed_clearance.visit_with_lapsed_clearance(database, **WINDOW)

    assert report.lapses == 1
    assert report.rows[0].kind == "dbs"
    assert report.rows[0].days_lapsed == 4


def test_a_visit_before_the_expiry_is_left_out(database: Database, seeded: None) -> None:
    a_clearance(
        database,
        credential_id="cred_2",
        issued_on=date(2023, 1, 10),
        expires_on=date(2026, 6, 1),
    )
    a_visit(database, CLOCK.now(), day_on=date(2026, 1, 9), state=VisitState.COMPLETED)

    assert visit_with_lapsed_clearance.visit_with_lapsed_clearance(database, **WINDOW).rows == ()


def test_a_renewal_before_the_visit_clears_the_lapse(database: Database, seeded: None) -> None:
    a_clearance(
        database,
        credential_id="cred_3",
        issued_on=date(2023, 1, 10),
        expires_on=date(2026, 1, 5),
    )
    a_clearance(
        database,
        credential_id="cred_4",
        issued_on=date(2026, 1, 6),
        expires_on=date(2027, 1, 6),
    )
    a_visit(database, CLOCK.now(), day_on=date(2026, 1, 9), state=VisitState.COMPLETED)

    assert visit_with_lapsed_clearance.visit_with_lapsed_clearance(database, **WINDOW).rows == ()


def test_a_backwards_window_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        visit_with_lapsed_clearance.visit_with_lapsed_clearance(
            database, start=date(2026, 2, 1), end=date(2026, 1, 1)
        )


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    assert isinstance(
        json_ok(
            capsys,
            "report",
            "visit-with-lapsed-clearance",
            "--from",
            "2026-01-01",
            "--to",
            "2026-01-31",
        ),
        list,
    )


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys,
        "report",
        "visit-with-lapsed-clearance",
        "--from",
        "2026-01-01",
        "--to",
        "2026-01-31",
        "--csv",
    )

    assert status == 0
    assert out.splitlines()[0] == (
        "visit_id,carer_reference,client_reference,visit_date,kind,expired_on,days_lapsed"
    )
