"""How often a client's care is rewritten, and who it keeps happening to.

A churn report is only honest if a rewrite is counted as a version rather than as a
client, so the tests pin the window a version starts in, the second version of one plan,
and the share that is a rewrite rather than an arrival.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import plan_churn, plans
from rotessa.errors import InputError
from rotessa.store.database import Database
from tests.cli_harness import json_ok, run, seed
from tests.factories import CLIENT_ID

CLOCK = FrozenClock(datetime(2026, 4, 20, 18, 0, tzinfo=timezone.utc))


def a_plan(database: Database, *, starts_on: date, client_id: str = CLIENT_ID) -> None:
    """A version of a client's care starting on a day."""
    plans.create_plan(
        database, CLOCK, client_id=client_id, starts_on=starts_on, actor="coordinator"
    )


def test_a_second_version_in_the_window_is_a_rewrite(database: Database, seeded: None) -> None:
    a_plan(database, starts_on=date(2026, 3, 2))
    a_plan(database, starts_on=date(2026, 3, 20))

    churn = plan_churn.plan_churn(database, start=date(2026, 3, 1), end=date(2026, 3, 31))

    assert churn.versions == 2
    assert churn.clients == 1
    assert churn.rewrite_bp == 5_000
    assert [(row.client_reference, row.versions) for row in churn.rewritten] == [("CLI-0001", 2)]
    assert churn.rewritten[0].last_starts_on == date(2026, 3, 20)


def test_a_version_that_starts_outside_the_window_is_left_out(
    database: Database, seeded: None
) -> None:
    a_plan(database, starts_on=date(2026, 2, 10))

    churn = plan_churn.plan_churn(database, start=date(2026, 3, 1), end=date(2026, 3, 31))

    assert churn.versions == 0
    assert churn.rewritten == ()
    assert churn.rewrite_bp == 0


def test_one_version_for_one_client_is_not_a_rewrite(database: Database, seeded: None) -> None:
    a_plan(database, starts_on=date(2026, 3, 2))

    churn = plan_churn.plan_churn(database, start=date(2026, 3, 1), end=date(2026, 3, 31))

    assert churn.versions == 1
    assert churn.clients == 1
    assert churn.rewrite_bp == 0


def test_a_backwards_window_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        plan_churn.plan_churn(database, start=date(2026, 4, 1), end=date(2026, 3, 1))


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    payload = json_ok(capsys, "report", "plan-churn", "--from", "2026-03-01", "--to", "2026-03-31")

    assert payload["versions"] == 1
    assert payload["clients"] == 1
    assert payload["rewritten"][0]["client"] == "CLI-0001"


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys, "report", "plan-churn", "--from", "2026-03-01", "--to", "2026-03-31", "--csv"
    )

    assert status == 0
    assert out.splitlines()[0] == "client,versions,last_started"
    assert out.splitlines()[1] == "CLI-0001,1,2026-03-02"


def test_the_table_says_how_much_of_it_is_a_rewrite(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys, "report", "plan-churn", "--from", "2026-03-01", "--to", "2026-03-31"
    )

    assert status == 0
    assert "% rewrites" in out
