"""Contracts that agree no time to pay."""

from __future__ import annotations

from datetime import datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import funder_no_terms
from rotessa.specs.enums import FunderStatus
from rotessa.store import parties as funder_store
from rotessa.store.database import Database
from tests.cli_harness import json_ok, run, seed
from tests.factories import FUNDER_ID

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))


def test_a_contract_with_no_terms_is_listed(database: Database, seeded: None) -> None:
    funder_store.update_funder(database, FUNDER_ID, {"payment_terms_days": 0})

    report = funder_no_terms.funder_no_terms(database)

    assert [row.funder_reference for row in report.rows] == ["FUN-001"]
    assert report.funders == 1


def test_a_contract_with_terms_is_left_out(database: Database, seeded: None) -> None:
    funder_store.update_funder(database, FUNDER_ID, {"payment_terms_days": 30})

    assert funder_no_terms.funder_no_terms(database).rows == ()


def test_a_closed_contract_is_not_counted(database: Database, seeded: None) -> None:
    funder_store.update_funder(
        database,
        FUNDER_ID,
        {"payment_terms_days": 0, "status": str(FunderStatus.CLOSED)},
    )

    report = funder_no_terms.funder_no_terms(database)

    assert report.rows == ()
    assert report.active_funders == 0


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    assert isinstance(json_ok(capsys, "report", "funder-no-terms"), list)


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(capsys, "report", "funder-no-terms", "--csv")

    assert status == 0
    assert out.splitlines()[0] == (
        "funder_reference,funder_name,hourly_rate,funded_minutes_per_week"
    )
