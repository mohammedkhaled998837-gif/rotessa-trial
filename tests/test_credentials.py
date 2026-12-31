"""Clearances: recording them, and what an expired one stops.

The rules under test are the ones an inspection asks about: a clearance has an
end date, a renewal is a new row rather than an edit, and a carer whose DBS has
run out cannot be sent to a client. A carer with no record at all is a
different case and must keep working, because every agency adopting the tool
starts with a paper register.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import compliance, cover, coverage
from rotessa.domain import credentials as credential_service
from rotessa.errors import DuplicateError, InputError, RuleError
from rotessa.specs.enums import CredentialKind, VisitState
from rotessa.store.database import Database
from tests.factories import CARER_ID, a_visit, seed_desk

CLOCK = FrozenClock(datetime(2026, 3, 16, 9, 0, tzinfo=timezone.utc))
TODAY = date(2026, 3, 16)
MONDAY = date(2026, 3, 16)


@pytest.fixture
def desk(database: Database) -> Database:
    """One funder, one client and one carer."""
    seed_desk(database, CLOCK.now())
    return database


def record(database: Database, **kwargs: object) -> object:
    """Record one clearance with the fields a test does not care about filled in."""
    fields: dict[str, object] = {
        "carer_id": CARER_ID,
        "kind": CredentialKind.DBS,
        "issued_on": date(2024, 1, 10),
        "expires_on": date(2027, 1, 9),
        "actor": "manager",
    }
    fields.update(kwargs)
    return credential_service.record(database, CLOCK, **fields)  # type: ignore[arg-type]


def test_a_recorded_clearance_is_listed_with_its_end_date(desk: Database) -> None:
    record(desk, reference="DBS-77123")

    held = credential_service.held_by(desk, CARER_ID)

    assert len(held) == 1
    assert held[0].kind is CredentialKind.DBS
    assert held[0].reference == "DBS-77123"
    assert held[0].expires_on == date(2027, 1, 9)


def test_a_renewal_keeps_the_one_it_replaces(desk: Database) -> None:
    record(desk, issued_on=date(2024, 1, 10), expires_on=date(2026, 1, 9))
    record(desk, issued_on=date(2025, 12, 20), expires_on=date(2028, 12, 19))

    held = credential_service.held_by(desk, CARER_ID)
    latest = credential_service.held_by(desk, CARER_ID)[0]

    assert len(held) == 2
    assert latest.issued_on == date(2025, 12, 20)


def test_a_clearance_dated_in_the_future_is_refused(desk: Database) -> None:
    with pytest.raises(InputError) as caught:
        record(desk, issued_on=TODAY + timedelta(days=1), expires_on=date(2027, 1, 9))

    assert "future" in str(caught.value)


def test_an_end_date_before_the_issue_date_is_refused(desk: Database) -> None:
    with pytest.raises(InputError) as caught:
        record(desk, issued_on=date(2024, 1, 10), expires_on=date(2024, 1, 9))

    assert "on or before" in str(caught.value)


def test_a_clearance_that_expires_needs_its_end_date(desk: Database) -> None:
    with pytest.raises(InputError) as caught:
        record(desk, kind=CredentialKind.FIRST_AID, expires_on=None)

    assert "needs the day it expires" in str(caught.value)


def test_an_other_clearance_may_have_no_end_date(desk: Database) -> None:
    recorded = record(desk, kind=CredentialKind.OTHER, expires_on=None, note="in-house induction")

    assert recorded.expires_on is None  # type: ignore[attr-defined]


def test_the_same_clearance_cannot_be_recorded_twice(desk: Database) -> None:
    record(desk)

    with pytest.raises(DuplicateError) as caught:
        record(desk)

    assert "issued that day" in str(caught.value)


def test_a_lapsed_dbs_stops_a_carer_being_offered(desk: Database) -> None:
    record(desk, issued_on=date(2024, 1, 10), expires_on=date(2026, 3, 15))
    visit = a_visit(desk, CLOCK.now(), day_on=MONDAY, state=VisitState.PLANNED)

    available, refused = coverage.candidates(desk, visit)

    assert available == []
    assert refused[0].reason == "their background check clearance lapsed on 2026-03-15"


def test_a_lapsed_dbs_stops_a_carer_being_assigned_by_name(desk: Database) -> None:
    record(desk, issued_on=date(2024, 1, 10), expires_on=date(2026, 3, 15))
    visit = a_visit(desk, CLOCK.now(), day_on=MONDAY, state=VisitState.PLANNED)

    with pytest.raises(RuleError) as caught:
        coverage.assign(desk, CLOCK, visit_id=visit.id, carer_reference="CAR-001", actor="manager")

    assert "clearance lapsed" in str(caught.value)


def test_cover_leaves_a_visit_uncovered_when_the_only_carer_has_lapsed(desk: Database) -> None:
    record(
        desk,
        kind=CredentialKind.RIGHT_TO_WORK,
        issued_on=date(2024, 1, 10),
        expires_on=date(2026, 3, 1),
    )
    a_visit(desk, CLOCK.now(), day_on=MONDAY, state=VisitState.PLANNED)

    result = cover.cover(desk, CLOCK, start=MONDAY, end=MONDAY, actor="manager")

    assert result.assigned == ()
    assert result.uncovered[0][2] == "their right to work clearance lapsed on 2026-03-01"


def test_a_carer_with_no_record_at_all_can_still_be_offered(desk: Database) -> None:
    visit = a_visit(desk, CLOCK.now(), day_on=MONDAY, state=VisitState.PLANNED)

    available, refused = coverage.candidates(desk, visit)

    assert [candidate.carer.reference for candidate in available] == ["CAR-001"]
    assert refused == []


def test_a_lapsed_first_aid_certificate_does_not_stop_work(desk: Database) -> None:
    record(
        desk,
        kind=CredentialKind.FIRST_AID,
        issued_on=date(2024, 1, 10),
        expires_on=date(2025, 1, 9),
    )
    visit = a_visit(desk, CLOCK.now(), day_on=MONDAY, state=VisitState.PLANNED)

    available, _ = coverage.candidates(desk, visit)

    assert [candidate.carer.reference for candidate in available] == ["CAR-001"]


def test_outstanding_reports_lapsed_missing_and_lapsing(desk: Database) -> None:
    record(
        desk,
        kind=CredentialKind.FIRST_AID,
        issued_on=date(2024, 1, 10),
        expires_on=date(2026, 3, 1),
    )
    record(
        desk,
        kind=CredentialKind.RIGHT_TO_WORK,
        issued_on=date(2024, 1, 10),
        expires_on=date(2026, 4, 1),
    )

    rows = credential_service.outstanding(desk, as_of=TODAY, within_days=30)

    states = [(str(row.kind), row.state, row.days_left) for row in rows]
    assert states == [
        ("first_aid", "expired", -15),
        ("dbs", "missing", None),
        ("right_to_work", "expiring", 16),
    ]
    assert credential_service.count_by_state(rows) == {"expired": 1, "missing": 1, "expiring": 1}


def test_outstanding_is_quiet_when_everything_is_current(desk: Database) -> None:
    record(desk)
    record(
        desk,
        kind=CredentialKind.RIGHT_TO_WORK,
        issued_on=date(2024, 1, 10),
        expires_on=date(2027, 1, 9),
    )

    rows = credential_service.outstanding(desk, as_of=TODAY, within_days=30)

    assert rows == []


def test_a_negative_warning_window_is_refused(desk: Database) -> None:
    with pytest.raises(InputError) as caught:
        credential_service.outstanding(desk, as_of=TODAY, within_days=-1)

    assert "cannot be negative" in str(caught.value)


def test_the_compliance_page_counts_lapsed_and_missing_clearances(desk: Database) -> None:
    record(desk, issued_on=date(2024, 1, 10), expires_on=date(2026, 3, 15))

    summary = compliance.summarise(desk, start=MONDAY, end=MONDAY)

    assert summary.credentials_expired == 1
    assert summary.credentials_missing == 1
    assert summary.credentials_expiring == 0
