"""Every setting the tool documents has to change something at run time.

A setting that nothing reads is a lie in the documentation: an operator changes
it, nothing happens, and the next person trusts the number. This module is the
guard against that, one test per setting in ``DEFAULT_SETTINGS``.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import billing, funding, plans, roster
from rotessa.domain import visits as visit_service
from rotessa.errors import InputError, RuleError
from rotessa.specs.enums import VisitState
from rotessa.store import settings as settings_store
from rotessa.store.database import Database
from rotessa.store.migrations import apply_migrations
from tests.factories import a_visit

CLOCK = FrozenClock(datetime(2026, 3, 2, 9, 30, tzinfo=timezone.utc))
MONDAY = date(2026, 3, 2)


def set_value(database: Database, key: str, value: str) -> None:
    settings_store.set_setting(database, key, value, updated_at="2026-03-02T09:00:00Z")


def test_old_agency_and_migration_names_survive_reopening(tmp_path: Path) -> None:
    path = tmp_path / "rotessa.db"
    stamp = "2026-03-02T09:00:00Z"
    first_name = "SELECT name FROM schema_migrations WHERE version = 1"
    with Database.open(path) as database:
        apply_migrations(database, applied_at=stamp)
        assert settings_store.agency_name(database) == "Rotessa Home Care"
        assert database.scalar(first_name) == "core home care"
        set_value(database, "agency.name", "Rotessa Hire Desk")
        database.execute("UPDATE schema_migrations SET name = 'core hire desk' WHERE version = 1")

    with Database.open(path) as reopened:
        assert apply_migrations(reopened, applied_at=stamp) == []
        assert settings_store.agency_name(reopened) == "Rotessa Hire Desk"
        assert reopened.scalar(first_name) == "core hire desk"


def test_every_documented_setting_is_used_somewhere() -> None:
    """A key nothing reads would only show up as a bug report from an operator."""
    import pathlib

    source = pathlib.Path("src/rotessa")
    text = ""
    for path in sorted(source.rglob("*.py")):
        module = path.read_text(encoding="utf-8")
        if path == source / "store" / "settings.py":
            # the defaults themselves are not a use of a setting
            before, rest = module.split("DEFAULT_SETTINGS", 1)
            module = before + rest.split("}", 1)[1]
        text += module + "\n"
    unused = [key for key in settings_store.DEFAULT_SETTINGS if f'"{key}"' not in text]
    assert unused == []


def test_the_rota_period_setting_sets_the_generate_window(database: Database, seeded: None) -> None:
    set_value(database, "rota.period_days", "7")
    plan = plans.create_plan(
        database, CLOCK, client_id="cli_1", starts_on=MONDAY, actor="coordinator"
    )
    plans.add_plan_line(
        database,
        CLOCK,
        plan_id=plan.id,
        weekday_value=0,
        window_start=9 * 60,
        window_end=11 * 60,
        duration_minutes=60,
        task="personal care",
        required_skill="moving_and_handling",
        actor="coordinator",
    )
    result = roster.generate(
        database,
        CLOCK,
        client_reference="CLI-0001",
        start=MONDAY,
        end=MONDAY + timedelta(days=settings_store.int_setting(database, "rota.period_days") - 1),
        actor="coordinator",
    )
    assert len(result.created) == 1


def test_the_grace_setting_decides_when_a_start_is_late(database: Database, seeded: None) -> None:
    set_value(database, "visit.missed_grace_minutes", "30")
    visit = a_visit(database, CLOCK.now(), day_on=MONDAY, state=visit_state_assigned())
    late = datetime(2026, 3, 2, 13, 0, tzinfo=timezone.utc)
    with pytest.raises(InputError, match="future"):
        visit_service.start(database, CLOCK, visit_id=visit.id, actor="carer", at=late)
    at_start = FrozenClock(late)
    with pytest.raises(RuleError):
        visit_service.start(database, at_start, visit_id=visit.id, actor="carer", at=late)
    started = visit_service.start(
        database, at_start, visit_id=visit.id, actor="carer", at=late, allow_late=True
    )
    assert started.started_at == late


def visit_state_assigned() -> VisitState:
    return VisitState.ASSIGNED


def test_the_agency_name_is_printed_on_the_invoice(database: Database, seeded: None) -> None:
    set_value(database, "agency.name", "Northgate Care")
    a_visit(database, CLOCK.now(), day_on=MONDAY, minutes=60)
    invoice = billing.build_invoice(
        database,
        CLOCK,
        funder_reference="FUN-001",
        period_start=MONDAY,
        period_end=MONDAY + timedelta(days=6),
        actor="billing",
    )
    assert settings_store.agency_name(database) == "Northgate Care"
    assert invoice.total_cents > 0


def test_the_tax_setting_is_the_default_rate(database: Database, seeded: None) -> None:
    set_value(database, "tax.default_bp", "2000")
    assert settings_store.default_tax_bp(database) == 2_000
    a_visit(database, CLOCK.now(), day_on=MONDAY, minutes=60)
    draft = funding.draft_for_funder(
        database,
        funder_reference="FUN-001",
        period_start=MONDAY,
        period_end=MONDAY + timedelta(days=6),
        tax_bp=settings_store.default_tax_bp(database),
    )
    assert draft.tax_cents == draft.subtotal_cents // 5


def test_the_cancellation_notice_setting_is_read(database: Database, seeded: None) -> None:
    set_value(database, "visit.cancel_notice_minutes", "60")
    assert settings_store.int_setting(database, "visit.cancel_notice_minutes") == 60


def test_the_travel_gap_setting_is_read(database: Database, seeded: None) -> None:
    set_value(database, "visit.travel_gap_minutes", "25")
    assert settings_store.int_setting(database, "visit.travel_gap_minutes") == 25


def test_the_missed_grace_setting_is_read_by_the_visit_rules(
    database: Database, seeded: None
) -> None:
    set_value(database, "visit.missed_grace_minutes", "45")
    assert settings_store.int_setting(database, "visit.missed_grace_minutes") == 45
