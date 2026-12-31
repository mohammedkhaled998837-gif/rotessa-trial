"""The care routes: plans, rates, clearances, incidents, complaints, the pack."""

from __future__ import annotations

from pathlib import Path

import pytest

from tests.cli_harness import (
    a_completed_visit,
    generated_visit,
    json_ok,
    json_run,
    run,
    seed,
    week_of_care,
)


def test_a_rate_can_be_scheduled_and_listed(capsys: pytest.CaptureFixture[str], desk: str) -> None:
    seed(capsys)
    rate = json_ok(capsys, "funder", "rate", "FUN-001", "--from", "2026-04-01", "--rate", "25.50")
    assert rate["hourly_rate_cents"] == 2_550
    assert rate["effective_from"] == "2026-04-01"
    schedule = json_ok(capsys, "funder", "rates", "FUN-001")
    assert [row["effective_from"] for row in schedule] == ["2026-04-01"]
    status, out, _ = run(capsys, "funder", "rates", "FUN-001")
    assert status == 0
    assert "2026-04-01" in out


def test_a_rate_on_a_day_that_already_has_one_is_refused(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)
    assert (
        run(capsys, "funder", "rate", "FUN-001", "--from", "2026-04-01", "--rate", "25.50")[0] == 0
    )
    status, _, err = run(
        capsys, "funder", "rate", "FUN-001", "--from", "2026-04-01", "--rate", "26"
    )
    assert status == 2
    assert "already has a rate" in err


def test_a_plan_review_rolls_the_plan_forward(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)
    reviewed = json_ok(capsys, "plan", "review", "CLI-0001", "--on", "2026-04-01")
    assert reviewed["version"] == 2
    assert reviewed["review_due_on"] == "2026-06-30"
    history = json_ok(capsys, "plan", "history", "CLI-0001")
    assert [row["version"] for row in history] == [1, 2]
    assert [row["state"] for row in history] == ["superseded", "active"]
    status, out, _ = run(capsys, "plan", "history", "CLI-0001")
    assert status == 0
    assert "superseded" in out


def test_a_dose_due_with_no_answer_fails_the_morning_check(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)
    medication = json_ok(
        capsys,
        "med",
        "add",
        "CLI-0001",
        "--name",
        "Metformin",
        "--dose",
        "500mg",
        "--route",
        "oral",
        "--at",
        "08:00",
        "--from",
        "2026-03-01",
    )
    assert medication["due_at"] == "08:00"
    status, doses = json_run(capsys, "med", "due", "--on", "2026-03-02")
    assert status == 1
    assert doses[0]["recorded"] is False
    assert (
        run(
            capsys,
            "med",
            "record",
            medication["id"],
            "--outcome",
            "given",
            "--on",
            "2026-03-02",
            "--note",
            "with breakfast",
        )[0]
        == 0
    )
    doses = json_ok(capsys, "med", "due", "--on", "2026-03-02")
    assert doses[0]["outcome"] == "given"


def test_adherence_reports_the_gaps_in_a_period(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)
    medication = json_ok(
        capsys,
        "med",
        "add",
        "CLI-0001",
        "--name",
        "Metformin",
        "--dose",
        "500mg",
        "--route",
        "oral",
        "--at",
        "08:00",
        "--from",
        "2026-03-01",
    )
    assert (
        run(capsys, "med", "record", medication["id"], "--outcome", "given", "--on", "2026-03-02")[
            0
        ]
        == 0
    )
    rows = json_ok(capsys, "med", "adherence", "--from", "2026-03-02", "--to", "2026-03-04")
    assert rows[0]["due"] == 3
    assert rows[0]["given"] == 1
    assert rows[0]["unrecorded"] == 2
    assert rows[0]["adherence_bp"] == 3_333
    status, out, _ = run(capsys, "med", "adherence", "--from", "2026-03-02", "--to", "2026-03-04")
    assert status == 0
    assert "33.3%" in out


def test_the_compliance_report_reads_one_page(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)
    a_completed_visit(capsys)
    summary = json_ok(capsys, "report", "compliance", "--from", "2026-03-02", "--to", "2026-03-08")
    assert summary["visits_scheduled"] == 1
    assert summary["visits_completed"] == 1
    assert summary["completion_bp"] == 10_000
    status, out, _ = run(
        capsys, "report", "compliance", "--from", "2026-03-02", "--to", "2026-03-08"
    )
    assert status == 0
    assert "Compliance 2026-03-02..2026-03-08" in out
    assert "medication" in out


def test_a_rota_proposal_shows_the_plan_without_writing_it(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)
    json_ok(capsys, "rota", "generate", "CLI-0001", "--from", "2026-03-02", "--to", "2026-03-08")
    proposals = json_ok(capsys, "rota", "propose", "--from", "2026-03-02", "--to", "2026-03-08")
    assert proposals[0]["carer"] == "CAR-0001"
    # the proposal changed nothing: the visit still has no carer
    _, day = json_run(capsys, "visit", "day", "--on", "2026-03-02")
    assert not day[0]["carer"]
    status, out, _ = run(capsys, "rota", "propose", "--from", "2026-03-02", "--to", "2026-03-08")
    assert status == 0
    assert "CAR-0001" in out


def test_visit_alternatives_list_the_carers_and_the_refusals(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)
    visit_id = generated_visit(capsys)
    rows = json_ok(capsys, "visit", "alternatives", visit_id)
    assert rows[0]["carer"] == "CAR-0001"
    assert rows[0]["can_take"] is True
    status, out, _ = run(capsys, "visit", "alternatives", visit_id)
    assert status == 0
    assert "can take it" in out


def test_closing_a_client_with_visits_needs_the_flag(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)
    generated_visit(capsys)
    status, _, err = run(capsys, "client", "status", "CLI-0001", "--status", "closed")
    assert status == 2
    assert "still has visits" in err
    assert (
        run(
            capsys,
            "client",
            "status",
            "CLI-0001",
            "--status",
            "closed",
            "--release-visits",
            "--reason",
            "care ended",
        )[0]
        == 0
    )


def test_a_lapsed_clearance_is_reported_and_stops_the_cover(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)
    assert (
        run(
            capsys,
            "credential",
            "add",
            "CAR-0001",
            "--kind",
            "dbs",
            "--issued",
            "2024-01-10",
            "--expires",
            "2026-02-28",
        )[0]
        == 0
    )

    _, held = json_run(capsys, "credential", "list", "CAR-0001")
    assert held[0]["kind"] == "dbs"
    assert held[0]["expires_on"] == "2026-02-28"

    status, outstanding = json_run(capsys, "credential", "expiring", "--on", "2026-03-02")
    assert status == 1
    assert outstanding[0]["state"] == "expired"
    assert outstanding[0]["carer"] == "CAR-0001"

    json_ok(capsys, "rota", "generate", "CLI-0001", "--from", "2026-03-02", "--to", "2026-03-02")
    status, covered = json_run(
        capsys, "rota", "cover", "--from", "2026-03-02", "--to", "2026-03-02"
    )
    assert status == 1
    assert covered["assigned"] == 0
    assert (
        covered["uncovered"][0]["reason"] == "their background check clearance lapsed on 2026-02-28"
    )


def test_a_clearance_without_an_end_date_is_an_unusable_request(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)
    status, _, err = run(
        capsys, "credential", "add", "CAR-0001", "--kind", "first_aid", "--issued", "2024-01-10"
    )
    assert status == 2
    assert "needs the day it expires" in err


def test_the_inspection_pack_is_written_and_never_overwritten(
    capsys: pytest.CaptureFixture[str], desk: str, tmp_path: Path
) -> None:
    seed(capsys)
    week_of_care(capsys)
    out = tmp_path / "inspection"

    status, written = json_run(
        capsys, "report", "pack", "--from", "2026-03-02", "--to", "2026-03-08", "--out", str(out)
    )
    assert status == 0
    assert written["rows"] > 0
    assert (out / "manifest.json").exists()
    assert (out / "cover.csv").exists()

    status, _ = json_run(
        capsys, "report", "pack", "--from", "2026-03-02", "--to", "2026-03-08", "--out", str(out)
    )
    assert status == 2


def test_a_contract_with_live_clients_cannot_be_closed(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, _, err = run(capsys, "funder", "status", "FUN-001", "--status", "closed")
    assert status == 2
    assert "still has active clients" in err

    assert (
        run(
            capsys,
            "client",
            "status",
            "CLI-0001",
            "--status",
            "closed",
            "--reason",
            "care ended",
        )[0]
        == 0
    )
    closed = json_ok(
        capsys,
        "funder",
        "status",
        "FUN-001",
        "--status",
        "closed",
        "--reason",
        "contract ended",
    )
    assert closed["status"] == "closed"


def test_a_weekly_pattern_keeps_a_carer_off_that_day(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)
    added = json_ok(capsys, "carer", "pattern", "CAR-0001", "--weekday", "mon", "--note", "college")
    assert added["weekday"] == "Monday"
    assert added["note"] == "college"

    _, held = json_run(capsys, "carer", "patterns", "CAR-0001")
    assert held == [{"carer": "CAR-0001", "weekday": "Monday", "note": "college"}]

    json_ok(capsys, "rota", "generate", "CLI-0001", "--from", "2026-03-02", "--to", "2026-03-02")
    status, covered = json_run(
        capsys, "rota", "cover", "--from", "2026-03-02", "--to", "2026-03-02"
    )
    assert status == 1
    assert covered["uncovered"][0]["reason"] == "never works Mondays: college"


def test_publishing_a_week_freezes_it_until_the_carer_is_told(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)
    week_of_care(capsys)
    _, day = json_run(capsys, "visit", "day", "--on", "2026-03-02")
    visit_id = day[0]["id"]

    published = json_ok(capsys, "rota", "publish", "--week", "2026-03-02")
    assert published["week_start"] == "2026-03-02"

    status, _, err = run(capsys, "visit", "move", visit_id, "--from", "11:00", "--to", "12:00")
    assert status == 2
    assert "was published" in err

    status, _, _ = run(
        capsys,
        "visit",
        "move",
        visit_id,
        "--from",
        "11:00",
        "--to",
        "12:00",
        "--after-publish",
    )
    assert status == 0


def test_a_paused_client_is_not_covered_and_the_reason_says_why(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)
    json_ok(
        capsys,
        "client",
        "pause",
        "CLI-0001",
        "--from",
        "2026-03-02",
        "--to",
        "2026-03-08",
        "--reason",
        "hospital",
    )
    _, held = json_run(capsys, "client", "pauses", "CLI-0001")
    assert held[0]["reason"] == "hospital"

    generated = json_ok(
        capsys, "rota", "generate", "CLI-0001", "--from", "2026-03-02", "--to", "2026-03-08"
    )
    assert generated["created"] == 0
    assert generated["paused"] == 1


def test_a_late_start_shows_up_in_the_lateness_report(
    capsys: pytest.CaptureFixture[str], desk: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    # The run's clock is fixed, so the visit starts half an hour into its window
    # and the answer does not change with the hour the suite is run at.
    monkeypatch.setenv("ROTESSA_NOW", "2026-03-02T11:30:00+00:00")
    seed(capsys)
    a_completed_visit(capsys)

    _, late = json_run(capsys, "report", "lateness", "--from", "2026-03-02", "--to", "2026-03-08")
    assert len(late) == 1
    assert late[0]["client"] == "CLI-0001"
    assert late[0]["late_minutes"] > 0

    _, quiet = json_run(capsys, "report", "lateness", "--from", "2026-04-06", "--to", "2026-04-12")
    assert quiet == []


def test_a_completed_visit_without_a_note_is_reported(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)
    visit_id = a_completed_visit(capsys)

    _, rows = json_run(capsys, "report", "notes", "--from", "2026-03-02", "--to", "2026-03-08")
    assert [row["visit_id"] for row in rows] == [visit_id]

    assert run(capsys, "visit", "note", visit_id, "--text", "ate a full breakfast")[0] == 0
    _, after = json_run(capsys, "report", "notes", "--from", "2026-03-02", "--to", "2026-03-08")
    assert after == []


def test_an_incident_is_followed_to_its_close_through_the_cli(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)
    incident = json_ok(
        capsys,
        "incident",
        "report",
        "CLI-0001",
        "--on",
        "2026-03-02",
        "--category",
        "fall",
        "--severity",
        "high",
        "--summary",
        "found beside the bed, no injury",
    )
    incident_id = incident["id"]

    status, _, err = run(capsys, "incident", "close", incident_id)
    assert status == 2
    assert "no actions recorded" in err

    action = json_ok(
        capsys,
        "incident",
        "action",
        incident_id,
        "--text",
        "review the night-time check",
        "--owner",
        "coordinator",
        "--due",
        "2026-03-09",
    )
    status, _, err = run(capsys, "incident", "close", incident_id)
    assert status == 2
    assert "still open" in err

    assert run(capsys, "incident", "done", incident_id, action["id"])[0] == 0
    closed = json_ok(capsys, "incident", "close", incident_id)
    assert closed["state"] == "closed"

    _, shown = json_run(capsys, "incident", "show", incident_id)
    assert shown["incident"]["state"] == "closed"
    assert shown["actions"][0]["done_by"] == "coordinator"

    status, open_rows = json_run(capsys, "report", "incidents", "--as-of", "2026-03-20")
    assert status == 0
    assert open_rows == []


def test_an_incident_left_open_past_a_month_fails_the_check(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)
    json_ok(
        capsys,
        "incident",
        "report",
        "CLI-0001",
        "--on",
        "2026-03-02",
        "--category",
        "fall",
        "--severity",
        "medium",
        "--summary",
        "slipped getting out of the chair, no injury",
    )

    status, rows = json_run(capsys, "report", "incidents", "--as-of", "2026-04-30")
    assert status == 1
    assert rows[0]["days_open"] == 59


def test_a_complaint_runs_on_its_timescales_through_the_cli(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)
    complaint = json_ok(
        capsys,
        "complaint",
        "add",
        "CMP-001",
        "--raised-by",
        "Ruth Mensah",
        "--summary",
        "the carer arrived forty minutes late and did not ring",
        "--received",
        "2026-03-02",
    )
    assert complaint["state"] == "open"

    status, open_rows = json_run(capsys, "report", "complaints", "--as-of", "2026-04-30")
    assert status == 1
    assert open_rows[0]["acknowledge_overdue"] is True

    # The reference on the letter is enough; nobody has to hold the id.
    assert run(capsys, "complaint", "acknowledge", "CMP-001", "--on", "2026-03-03")[0] == 0
    assert (
        run(
            capsys,
            "complaint",
            "respond",
            "CMP-001",
            "--outcome",
            "the office now rings ahead when a carer is delayed",
            "--on",
            "2026-03-20",
        )[0]
        == 0
    )
    closed = json_ok(capsys, "complaint", "close", "CMP-001", "--on", "2026-03-21")
    assert closed["state"] == "closed"

    shown = json_ok(capsys, "complaint", "show", "CMP-001")
    assert shown["responded_on"] == "2026-03-20"

    status, open_rows = json_run(capsys, "report", "complaints", "--as-of", "2026-04-30")
    assert status == 0
    assert open_rows == []
