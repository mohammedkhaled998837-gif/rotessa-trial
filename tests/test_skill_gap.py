"""The skills the plans ask for against the carers who can deliver them.

The gap is upstream of an uncovered visit, so the tests pin the demand to the active
plans, the supply to the active carers, and the skill nobody holds to the top of the list.
"""

from __future__ import annotations

from datetime import datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import skill_gap
from rotessa.specs.enums import CarerStatus
from rotessa.store import carers as carer_store
from rotessa.store.database import Database
from tests.cli_harness import json_ok, run, seed

CLOCK = FrozenClock(datetime(2026, 4, 20, 18, 0, tzinfo=timezone.utc))


def a_plan_line(capsys: pytest.CaptureFixture[str], skill: str, weekday: str = "tue") -> None:
    """A weekly line on the seeded client's plan, asking for one skill."""
    assert (
        run(
            capsys,
            "plan",
            "line",
            "CLI-0001",
            "--weekday",
            weekday,
            "--from",
            "09:00",
            "--to",
            "10:00",
            "--minutes",
            "60",
            "--task",
            "personal care",
            "--skill",
            skill,
        )[0]
        == 0
    )


def test_a_skill_no_active_carer_holds_is_at_the_top(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)
    a_plan_line(capsys, "peg feeding")

    payload = json_ok(capsys, "report", "skill-gap")

    assert payload["uncovered"] == ["peg feeding"]
    assert payload["skills"][0]["skill"] == "peg feeding"
    assert payload["skills"][0]["carers"] == 0
    assert payload["skills"][0]["plan_lines"] == 1


def test_a_skill_the_seeded_carer_holds_is_covered(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    payload = json_ok(capsys, "report", "skill-gap")

    assert payload["uncovered"] == []
    assert payload["skills"][0]["skill"] == "moving"
    assert payload["skills"][0]["carers"] == 1


def test_an_inactive_carer_is_not_capacity(database: Database, seeded: None) -> None:
    carer_store.update(database, "car_01", {"status": str(CarerStatus.INACTIVE)})

    report = skill_gap.skill_gap(database)

    assert report.skills == ()


def test_the_lines_per_carer_are_rounded_up(capsys: pytest.CaptureFixture[str], desk: str) -> None:
    seed(capsys)
    a_plan_line(capsys, "moving")
    a_plan_line(capsys, "moving", weekday="wed")

    payload = json_ok(capsys, "report", "skill-gap")

    # The seed's Monday line plus the two added: three lines and one carer.
    assert payload["skills"][0]["plan_lines"] == 3
    assert payload["skills"][0]["lines_per_carer"] == 3


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(capsys, "report", "skill-gap", "--csv")

    assert status == 0
    assert out.splitlines()[0] == "skill,plan_lines,carers,lines_per_carer"
    assert out.splitlines()[1].startswith("moving,1,1,")


def test_the_table_says_how_many_skills_are_uncovered(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(capsys, "report", "skill-gap")

    assert status == 0
    assert "skill(s) no active carer holds" in out
