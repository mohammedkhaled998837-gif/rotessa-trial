"""Metrics: counters are real numbers and the exposition format is valid."""

from __future__ import annotations

from datetime import datetime, timezone

from rotessa.clock import FrozenClock
from rotessa.domain import carers, parties, plans, roster
from rotessa.metrics import METRIC_HELP, counters, render_prometheus
from rotessa.store.database import Database

CLOCK = FrozenClock(datetime(2026, 3, 2, 7, 0, tzinfo=timezone.utc))


def test_counters_start_at_zero(database: Database) -> None:
    values = counters(database)
    assert values["rotessa_funders"] == 0
    assert values["rotessa_visits_uncovered"] == 0
    assert values["rotessa_outstanding_cents"] == 0


def test_counters_follow_the_data(database: Database) -> None:
    funder = parties.create_funder(
        database, CLOCK, name="City Council", hourly_rate_cents=2_400, actor="manager"
    )
    client = parties.create_client(
        database, CLOCK, name="Ada Mensah", funder_reference=funder.reference, actor="manager"
    )
    plan = plans.create_plan(
        database, CLOCK, client_id=client.id, starts_on=CLOCK.today(), actor="manager"
    )
    plans.add_plan_line(
        database,
        CLOCK,
        plan_id=plan.id,
        weekday_value=CLOCK.today().weekday(),
        window_start=540,
        window_end=660,
        duration_minutes=60,
        task="personal care",
        actor="manager",
    )
    carers.register_carer(
        database,
        CLOCK,
        name="Nadia Haddad",
        contracted_minutes_per_week=600,
        pay_rate_cents=1_500,
        actor="manager",
    )
    roster.generate(
        database,
        CLOCK,
        client_reference=client.reference,
        start=CLOCK.today(),
        end=CLOCK.today(),
        actor="manager",
    )
    values = counters(database)
    assert values["rotessa_funders"] == 1
    assert values["rotessa_clients"] == 1
    assert values["rotessa_carers_active"] == 1
    assert values["rotessa_visits_scheduled"] == 1
    assert values["rotessa_visits_uncovered"] == 1
    assert values["rotessa_audit_entries"] >= 5


def test_every_counter_is_documented(database: Database) -> None:
    assert set(METRIC_HELP) == set(counters(database))


def test_prometheus_output_has_help_and_type_lines(database: Database) -> None:
    text = render_prometheus(counters(database))
    lines = text.splitlines()
    assert any(line.startswith("# HELP rotessa_clients ") for line in lines)
    assert any(line.startswith("# TYPE rotessa_clients gauge") for line in lines)
    assert "rotessa_clients 0" in lines
    for name in counters(database):
        assert f"# HELP {name} " in text
        assert f"# TYPE {name} " in text
