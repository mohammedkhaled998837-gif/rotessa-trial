"""Incidents: a fact with a day, a category and a severity, and a sentence."""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import incidents as incident_service
from rotessa.errors import InputError, RuleError
from rotessa.specs.enums import (
    ClientStatus,
    IncidentCategory,
    IncidentSeverity,
    VisitState,
)
from rotessa.store import incidents as incident_store
from rotessa.store import parties as party_store
from rotessa.store.database import Database
from rotessa.store.records import Client
from tests.factories import a_visit

CLOCK = FrozenClock(datetime(2026, 3, 16, 18, 0, tzinfo=timezone.utc))
MONDAY = date(2026, 3, 2)


def report(database: Database, **kwargs: object) -> object:
    """Write one incident with the fields the test does not care about filled in."""
    fields: dict[str, object] = {
        "client_id": "cli_1",
        "category": IncidentCategory.FALL,
        "severity": IncidentSeverity.MEDIUM,
        "summary": "found on the floor beside the bed, no injury",
        "occurred_on": MONDAY,
        "actor": "carer",
    }
    fields.update(kwargs)
    return incident_service.report(database, CLOCK, **fields)  # type: ignore[arg-type]


def test_an_incident_is_written_down_and_can_be_read_back(database: Database, seeded: None) -> None:
    incident = report(database)
    found = incident_store.get(database, incident.id)  # type: ignore[attr-defined]
    assert found.category is IncidentCategory.FALL
    assert found.severity is IncidentSeverity.MEDIUM
    assert found.summary.startswith("found on the floor")
    assert found.reported_by == "carer"


def test_an_incident_needs_a_description(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        report(database, summary="   ")


def test_an_incident_can_point_at_the_visit_it_happened_on(
    database: Database, seeded: None
) -> None:
    visit = a_visit(database, CLOCK.now(), day_on=MONDAY, state=VisitState.COMPLETED)
    incident = report(database, visit_id=visit.id)
    assert incident.visit_id == visit.id  # type: ignore[attr-defined]


def test_an_incident_on_another_clients_visit_is_refused(database: Database, seeded: None) -> None:
    other = Client(
        id="cli_2",
        reference="CLI-0002",
        name="Sam Okafor",
        funder_id="fun_1",
        address_line1=None,
        city=None,
        postcode=None,
        telephone=None,
        risk_flags="",
        status=ClientStatus.ACTIVE,
        created_at=CLOCK.now(),
        updated_at=CLOCK.now(),
    )
    party_store.insert_client(database, other)
    visit = a_visit(database, CLOCK.now(), day_on=MONDAY, state=VisitState.COMPLETED)
    with pytest.raises(RuleError):
        report(database, visit_id=visit.id, client_id=other.id)


def test_an_incident_day_must_match_its_visit(database: Database, seeded: None) -> None:
    visit = a_visit(database, CLOCK.now(), day_on=MONDAY, state=VisitState.COMPLETED)
    with pytest.raises(InputError):
        report(database, visit_id=visit.id, occurred_on=MONDAY + timedelta(days=1))


def test_a_period_lists_only_its_own_incidents(database: Database, seeded: None) -> None:
    report(database)
    report(database, occurred_on=MONDAY + timedelta(days=10))
    found = incident_service.for_period(database, start=MONDAY, end=MONDAY + timedelta(days=6))
    assert len(found) == 1


def test_severity_counts_run_worst_first(database: Database, seeded: None) -> None:
    report(database, severity=IncidentSeverity.LOW)
    report(database, severity=IncidentSeverity.HIGH)
    report(database, severity=IncidentSeverity.HIGH)
    found = incident_service.for_period(database, start=MONDAY, end=MONDAY + timedelta(days=6))
    tally = incident_service.by_severity(found)
    assert [(row.severity.value, row.count) for row in tally] == [("high", 2), ("low", 1)]


def test_a_backwards_period_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        incident_service.for_period(database, start=MONDAY + timedelta(days=2), end=MONDAY)
