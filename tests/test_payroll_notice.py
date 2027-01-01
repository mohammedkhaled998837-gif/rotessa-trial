"""Recent pay stays off the chase list without reading as paid."""

import pytest

from rotessa.store.database import Database
from tests.cli_harness import json_run, run
from tests.factories import a_visit
from tests.test_payroll import CLOCK, MONDAY
from tests.test_payroll import run as run_pay


def test_chase_starts_on_day_fourteen(
    database: Database, seeded: None, capsys: pytest.CaptureFixture[str]
) -> None:
    a_visit(database, CLOCK.now(), day_on=MONDAY, minutes=60)
    assert run_pay(database) == 1
    command = ("--db", str(database.path), "report", "payroll", "--as-of")
    status, out, _ = run(capsys, *command, "2026-03-21")
    assert status == 0
    assert "15.00 open, chase from 2026-03-22" in out
    assert "has been paid" not in out
    assert json_run(capsys, *command, "2026-03-21") == (0, [])

    status, out, _ = run(capsys, *command, "2026-03-22")
    assert status == 1
    assert "CAR-001" in out
    assert "chase from" not in out
