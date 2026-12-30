"""The five defects a reviewer named, each as the case that used to fail.

Every test here is written from the report rather than from the code: the shape
of the failure is what it says, and the assertion is what the tool should have
answered.
"""

from __future__ import annotations

import json
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import pytest

from rotessa import pack
from rotessa.cli.main import main
from rotessa.clock import FrozenClock
from rotessa.domain import billing
from rotessa.specs.enums import ClientStatus
from rotessa.store import billing as billing_store
from rotessa.store import parties as party_store
from rotessa.store.database import Database
from rotessa.store.records import Client
from tests.factories import FUNDER_ID, a_visit, seed_desk

CLOCK = FrozenClock(datetime(2026, 4, 20, 18, 0, tzinfo=timezone.utc))
MONDAY = date(2026, 3, 2)
WEEK_END = MONDAY + timedelta(days=6)
ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture
def desk(database: Database) -> Database:
    seed_desk(database, CLOCK.now())
    return database


def build(desk: Database, **kwargs: object):
    fields: dict[str, object] = {
        "funder_reference": "FUN-001",
        "period_start": MONDAY,
        "period_end": WEEK_END,
        "actor": "billing",
    }
    fields.update(kwargs)
    return billing.build_invoice(desk, CLOCK, **fields)  # type: ignore[arg-type]


# ---------------------------------------------------------------- defect 1
def a_second_client(desk: Database) -> None:
    """A second client on the same funder, with a reference of their own."""
    now = CLOCK.now()
    party_store.insert_client(
        desk,
        Client(
            id="cli_2",
            reference="CLI-0002",
            name="Second Client",
            funder_id=FUNDER_ID,
            address_line1="14 Bridge Street",
            city="Leeds",
            postcode="LS1 4AP",
            telephone=None,
            risk_flags="",
            status=ClientStatus.ACTIVE,
            created_at=now,
            updated_at=now,
        ),
    )


def no_funded_minutes(desk: Database) -> None:
    """A funder whose cap is zero, so every delivered minute is unfunded."""
    party_store.update_funder(desk, FUNDER_ID, {"funded_minutes_per_week": 0})


def test_two_clients_over_the_cap_are_both_invoiced(desk: Database) -> None:
    """An unfunded line used to take the position number of the next client."""
    a_second_client(desk)
    no_funded_minutes(desk)
    a_visit(desk, CLOCK.now(), day_on=MONDAY, minutes=60)
    a_visit(desk, CLOCK.now(), day_on=MONDAY, minutes=60, client_id="cli_2")

    invoice = build(desk)

    lines = billing_store.lines_for(desk, invoice.id)
    assert [line.position for line in lines] == [0, 1]
    assert {line.client_reference for line in lines} == {"CLI-0001", "CLI-0002"}


def test_a_client_with_no_funded_minutes_gets_no_empty_line(desk: Database) -> None:
    """A funded line of zero minutes breaks CHECK(minutes > 0) and says nothing."""
    no_funded_minutes(desk)
    a_visit(desk, CLOCK.now(), day_on=MONDAY, minutes=60)

    invoice = build(desk)

    lines = billing_store.lines_for(desk, invoice.id)
    assert [line.minutes for line in lines] == [60]
    assert [line.amount_cents for line in lines] == [0]
    assert lines[0].funded is False


# ---------------------------------------------------------------- defect 2
def test_the_leave_command_honours_release(desk: Database, tmp_path: Path) -> None:
    """`carer leave --release` used to refuse because the flag was never passed."""
    database_path = tmp_path / "desk.db"
    environment = {"ROTESSA_DB": str(database_path), "ROTESSA_ACTOR": "coordinator"}
    monkeypatch = pytest.MonkeyPatch()
    monkeypatch.setenv("ROTESSA_DB", environment["ROTESSA_DB"])
    monkeypatch.setenv("ROTESSA_ACTOR", environment["ROTESSA_ACTOR"])
    try:
        assert main(["db", "init"]) == 0
        assert (
            main(
                [
                    "funder",
                    "add",
                    "--name",
                    "City Council",
                    "--rate",
                    "24.00",
                    "--funded-minutes",
                    "120",
                ]
            )
            == 0
        )
        assert main(["client", "add", "--name", "Ada Mensah", "--funder", "FUN-001"]) == 0
        assert main(["plan", "add", "CLI-0001", "--starts", "2026-03-02"]) == 0
        assert (
            main(
                [
                    "plan",
                    "line",
                    "CLI-0001",
                    "--weekday",
                    "mon",
                    "--from",
                    "09:00",
                    "--to",
                    "11:00",
                    "--minutes",
                    "60",
                    "--task",
                    "personal care",
                ]
            )
            == 0
        )
        assert (
            main(
                [
                    "carer",
                    "add",
                    "--name",
                    "Nadia Haddad",
                    "--contract",
                    "600",
                    "--pay",
                    "15.00",
                ]
            )
            == 0
        )
        assert (
            main(["rota", "generate", "CLI-0001", "--from", "2026-03-02", "--to", "2026-03-08"])
            == 0
        )
        assert main(["rota", "cover", "--from", "2026-03-02", "--to", "2026-03-08"]) == 0
        status = main(
            [
                "carer",
                "leave",
                "CAR-0001",
                "--from",
                "2026-03-02",
                "--to",
                "2026-03-08",
                "--reason",
                "flu",
                "--release",
            ]
        )
        assert status == 0
    finally:
        monkeypatch.undo()


# ---------------------------------------------------------------- defect 3
def test_global_json_before_the_subcommand_is_honoured(
    capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    """`rotessa --json client list` used to print the table anyway."""
    monkeypatch = pytest.MonkeyPatch()
    monkeypatch.setenv("ROTESSA_DB", str(tmp_path / "desk.db"))
    monkeypatch.setenv("ROTESSA_ACTOR", "coordinator")
    try:
        assert main(["db", "init"]) == 0
        capsys.readouterr()
        assert main(["--json", "client", "list"]) == 0
        printed = capsys.readouterr().out
        assert json.loads(printed) == []
    finally:
        monkeypatch.undo()


def test_a_global_actor_is_not_lost_to_the_subcommand(tmp_path: Path) -> None:
    """`rotessa --actor x ...` used to arrive at the command as no actor at all."""
    monkeypatch = pytest.MonkeyPatch()
    monkeypatch.setenv("ROTESSA_DB", str(tmp_path / "desk.db"))
    monkeypatch.delenv("ROTESSA_ACTOR", raising=False)
    try:
        assert main(["db", "init"]) == 0
        assert (
            main(
                ["--actor", "coordinator", "funder", "add", "--name", "Council", "--rate", "24.00"]
            )
            == 0
        )
    finally:
        monkeypatch.undo()


# ---------------------------------------------------------------- defect 5
def test_the_incident_page_has_a_column_for_every_value(desk: Database, tmp_path: Path) -> None:
    files = pack.build(desk, start=MONDAY, end=WEEK_END)
    incidents = next(page for page in files if page.name == "incidents.csv")

    header = incidents.rows[0]
    assert len(header) == len(set(header))
    for row in incidents.rows:
        assert len(row) == len(header), row


def test_the_compliance_page_counts_open_incidents_and_complaints(desk: Database) -> None:
    files = pack.build(desk, start=MONDAY, end=WEEK_END)
    compliance = next(page for page in files if page.name == "compliance.csv")

    figures = {row[0] for row in compliance.rows[1:]}
    assert {"complaints_open", "incidents_open"} <= figures


# ---------------------------------------------------------------- defect 4
def test_the_readme_quick_start_can_staff_its_own_visits(
    capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    """The example used to add a carer whose certificate was never recorded."""
    monkeypatch = pytest.MonkeyPatch()
    monkeypatch.setenv("ROTESSA_DB", str(tmp_path / "desk.db"))
    monkeypatch.setenv("ROTESSA_ACTOR", "coordinator")
    try:
        steps = [
            ["db", "init"],
            [
                "funder",
                "add",
                "--name",
                "City Council",
                "--rate",
                "24.00",
                "--funded-minutes",
                "120",
            ],
            ["client", "add", "--name", "Ada Mensah", "--funder", "FUN-001", "--city", "Leeds"],
            ["plan", "add", "CLI-0001", "--starts", "2026-03-02", "--review-due", "2026-06-01"],
            [
                "plan",
                "line",
                "CLI-0001",
                "--weekday",
                "mon",
                "--from",
                "09:00",
                "--to",
                "11:00",
                "--minutes",
                "60",
                "--task",
                "personal care",
                "--skill",
                "moving",
            ],
            [
                "carer",
                "add",
                "--name",
                "Nadia Haddad",
                "--contract",
                "600",
                "--pay",
                "15.00",
                "--skill",
                "moving",
            ],
            [
                "training",
                "add",
                "CAR-0001",
                "--course",
                "moving_and_handling",
                "--completed",
                "2026-02-02",
            ],
            ["rota", "generate", "CLI-0001", "--from", "2026-03-02", "--to", "2026-03-15"],
            ["rota", "cover", "--from", "2026-03-02", "--to", "2026-03-15"],
        ]
        for step in steps:
            assert main(step) == 0, step
        capsys.readouterr()
        assert main(["rota", "gaps", "--from", "2026-03-02", "--to", "2026-03-15"]) == 0
        assert "every visit has a carer" in capsys.readouterr().out.lower()
    finally:
        monkeypatch.undo()
