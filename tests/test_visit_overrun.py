"""A visit that ran far past its booking needs the sentence that explains it.

Delivering 200 minutes against a 60-minute booking was accepted silently, and the pay run paid for
all of it. A few minutes over is a carer finishing a cup of tea; twice the booking is care nobody
scheduled and money the funder will be asked for.
"""

from __future__ import annotations

from datetime import datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain.visits import overrun_is_material
from tests.cli_harness import json_ok, run, seed, week_of_care

CLOCK = FrozenClock(datetime(2026, 3, 2, 12, 0, tzinfo=timezone.utc))


def test_a_few_minutes_over_is_not_material():
    assert not overrun_is_material(60, 70)
    assert not overrun_is_material(60, 90)


def test_twice_the_booking_is_material():
    assert overrun_is_material(60, 200)
    assert overrun_is_material(30, 120)


def test_the_boundary_is_the_booking_or_thirty_minutes_whichever_is_larger():
    assert not overrun_is_material(60, 120)
    assert overrun_is_material(60, 121)
    assert not overrun_is_material(240, 300)
    assert overrun_is_material(240, 481)


def test_completing_far_over_the_booking_without_a_note_is_refused(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)
    week_of_care(capsys)
    visit_id = json_ok(capsys, "visit", "day", "--on", "2026-03-02")[0]["id"]
    assert run(capsys, "visit", "start", visit_id)[0] == 0
    status, _, err = run(capsys, "visit", "complete", visit_id, "--minutes", "200")
    assert status != 0
    assert "against 60 booked" in err


def test_a_note_lets_it_through_and_the_minutes_are_kept(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)
    week_of_care(capsys)
    visit_id = json_ok(capsys, "visit", "day", "--on", "2026-03-02")[0]["id"]
    assert run(capsys, "visit", "start", visit_id)[0] == 0
    body = json_ok(
        capsys,
        "visit",
        "complete",
        visit_id,
        "--minutes",
        "200",
        "--note",
        "client fell, stayed until the ambulance came",
    )
    assert body[0]["minutes_delivered"] == 200


def test_the_explicit_flag_closes_it_without_a_note(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)
    week_of_care(capsys)
    visit_id = json_ok(capsys, "visit", "day", "--on", "2026-03-02")[0]["id"]
    assert run(capsys, "visit", "start", visit_id)[0] == 0
    assert run(capsys, "visit", "complete", visit_id, "--minutes", "200", "--allow-long")[0] == 0
