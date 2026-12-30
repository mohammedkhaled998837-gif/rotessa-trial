"""What each contract's terms are, in one place.

The rate shown is the one in force on the day, so a contract whose rate was scheduled and not yet
applied reads as the old rate rather than as the new one.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import contract_terms
from rotessa.domain import rates as rate_rules
from rotessa.store import parties as party_store
from rotessa.store.database import Database
from tests.cli_harness import json_ok, run, seed
from tests.factories import FUNDER_ID

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))

AS_OF = date(2026, 3, 31)


def test_the_terms_are_read_from_the_contract(database: Database, seeded: None) -> None:
    report = contract_terms.contract_terms(database, as_of=AS_OF)

    row = report.rows[0]
    assert row.funder_reference == "FUN-001"
    assert row.hourly_rate_cents == 2_400
    assert row.funded_minutes_per_week == 600
    assert row.payment_terms_days == 30
    assert row.weekly_value_cents == 24_000
    assert report.weekly_value_cents == 24_000


def test_the_rate_shown_is_the_one_in_force(database: Database, seeded: None) -> None:
    rate_rules.schedule_funder_rate(
        database,
        CLOCK,
        funder=party_store.get_funder(database, FUNDER_ID),
        effective_from=date(2026, 4, 1),
        hourly_rate_cents=2_600,
        actor="billing",
    )

    before = contract_terms.contract_terms(database, as_of=date(2026, 3, 31))
    after = contract_terms.contract_terms(database, as_of=date(2026, 4, 30))

    assert before.rows[0].hourly_rate_cents == 2_400
    assert after.rows[0].hourly_rate_cents == 2_600


def test_a_contract_with_no_fixed_week_has_no_week_to_price(
    database: Database, seeded: None
) -> None:
    party_store.update_funder(database, FUNDER_ID, {"funded_minutes_per_week": None})

    report = contract_terms.contract_terms(database, as_of=AS_OF)

    assert report.rows[0].weekly_value_cents is None
    assert report.weekly_value_cents == 0


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(capsys, "report", "contract-terms", "--as-of", "2026-03-31")

    assert [row["funder_reference"] for row in rows] == ["FUN-001"]


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(capsys, "report", "contract-terms", "--as-of", "2026-03-31", "--csv")

    assert status == 0
    assert out.splitlines()[0] == (
        "funder_reference,funder_name,status,hourly_rate_cents,funded_minutes_per_week,"
        "payment_terms_days,retained_bp,arrears_limit_cents,weekly_value_cents"
    )
