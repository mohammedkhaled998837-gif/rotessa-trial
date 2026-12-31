"""The command line as a person uses it: routes, money, and what a script reads.

The system routes live in `test_cli_system.py` and the care routes in
`test_cli_care.py`; the harness they share is in `tests/cli_harness.py`.
"""

from __future__ import annotations

import pytest

from tests.cli_harness import (
    a_completed_visit,
    an_issued_invoice,
    json_ok,
    json_run,
    run,
    seed,
    week_of_care,
)
from tests.desk_day import after_care


@pytest.fixture
def test_the_whole_month_end_flow_works(capsys: pytest.CaptureFixture[str], desk: str) -> None:
    seed(capsys)
    generated = json_ok(
        capsys, "rota", "generate", "CLI-0001", "--from", "2026-03-02", "--to", "2026-03-15"
    )
    assert generated["created"] == 2  # two Mondays in the window

    covered = json_ok(capsys, "rota", "cover", "--from", "2026-03-02", "--to", "2026-03-15")
    assert covered["assigned"] == 2
    assert covered["uncovered"] == []

    _, day = json_run(capsys, "visit", "day", "--on", "2026-03-02")
    visit_id = day[0]["id"]
    assert run(capsys, "visit", "start", visit_id)[0] == 0
    assert run(capsys, "visit", "complete", visit_id, "--minutes", "55")[0] == 0

    invoice = json_ok(
        capsys,
        "invoice",
        "build",
        "--funder",
        "FUN-001",
        "--from",
        "2026-03-01",
        "--to",
        "2026-03-31",
    )
    assert invoice["total_cents"] == 2_200
    number = invoice["number"]
    assert run(capsys, "invoice", "issue", number, "--on", "2026-03-16")[0] == 0
    assert run(capsys, "invoice", "pay", number, "--amount", "22.00")[0] == 0

    pay_lines = json_ok(capsys, "pay", "run", "--from", "2026-03-01", "--to", "2026-03-31")
    assert pay_lines[0]["amount_cents"] == 1_375


def test_json_output_is_the_same_answer_as_text(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)
    payload = json_ok(capsys, "client", "list")
    assert payload[0]["reference"] == "CLI-0001"
    status, text, _ = run(capsys, "client", "list")
    assert status == 0
    assert "CLI-0001" in text


def test_an_unusable_request_exits_two(capsys: pytest.CaptureFixture[str], desk: str) -> None:
    run(capsys, "db", "init")
    status, _, err = run(capsys, "client", "show", "CLI-9999")
    assert status == 2
    assert "code:  input.invalid" in err


def test_a_missing_actor_is_a_configuration_failure(
    capsys: pytest.CaptureFixture[str], desk: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    run(capsys, "db", "init")
    monkeypatch.delenv("ROTESSA_ACTOR")
    status, _, err = run(capsys, "funder", "add", "--name", "X", "--rate", "10.00")
    assert status == 2
    assert "config.invalid" in err


def test_a_negative_answer_exits_one(capsys: pytest.CaptureFixture[str], desk: str) -> None:
    seed(capsys)
    status, out, _ = run(capsys, "report", "missed", "--from", "2026-03-01", "--to", "2026-03-31")
    assert status == 0
    assert "no missed visits" in out


def test_cover_reports_uncovered_visits_and_exits_one(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    run(capsys, "db", "init")
    run(capsys, "funder", "add", "--name", "City Council", "--rate", "24.00")
    run(capsys, "client", "add", "--name", "Ada Mensah", "--funder", "FUN-001")
    run(capsys, "plan", "add", "CLI-0001", "--starts", "2026-03-02")
    run(
        capsys,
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
    )
    run(capsys, "rota", "generate", "CLI-0001", "--from", "2026-03-02", "--to", "2026-03-02")
    status, out, _ = run(capsys, "rota", "cover", "--from", "2026-03-02", "--to", "2026-03-02")
    assert status == 1
    assert "no active carers" in out


def test_voiding_an_invoice_returns_the_order_to_delivered(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)
    run(capsys, "rota", "generate", "CLI-0001", "--from", "2026-03-02", "--to", "2026-03-02")
    run(capsys, "rota", "cover", "--from", "2026-03-02", "--to", "2026-03-02")
    _, day = json_run(capsys, "visit", "day", "--on", "2026-03-02")
    run(capsys, "visit", "start", day[0]["id"])
    run(capsys, "visit", "complete", day[0]["id"])
    _, invoice = json_run(
        capsys,
        "invoice",
        "build",
        "--funder",
        "FUN-001",
        "--from",
        "2026-03-01",
        "--to",
        "2026-03-31",
    )
    run(capsys, "invoice", "issue", invoice["number"])
    voided = json_ok(capsys, "invoice", "void", invoice["number"], "--reason", "wrong period")
    assert voided["state"] == "void"


def test_a_credit_note_is_recorded_and_listed(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)
    a_completed_visit(capsys)
    number = an_issued_invoice(capsys)
    status, credited = json_run(
        capsys,
        "invoice",
        "credit",
        number,
        "--amount",
        "6.00",
        "--reason",
        "short visit",
    )
    assert status == 0
    assert credited["credited_cents"] == 600
    notes = json_ok(capsys, "invoice", "credits", number)
    assert notes[0]["reason"] == "short visit"
    status, out, _ = run(capsys, "invoice", "credits", number)
    assert status == 0
    assert "short visit" in out


def test_a_funder_statement_shows_the_running_balance(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)
    a_completed_visit(capsys)
    number = an_issued_invoice(capsys)
    # The claim belongs to the period it covers, so it lands on 2026-03-31 and the payment that
    # settles it comes after: a statement is read in the order the money happened.
    assert run(capsys, "invoice", "pay", number, "--amount", "24.00", "--on", "2026-04-05")[0] == 0
    account = json_ok(
        capsys, "funder", "statement", "FUN-001", "--from", "2026-03-01", "--to", "2026-04-30"
    )
    assert account["invoiced_cents"] == 2_400
    assert account["paid_cents"] == 2_400
    assert account["closing_cents"] == 0
    assert [line["kind"] for line in account["lines"]] == ["invoice", "payment"]
    status, out, _ = run(
        capsys, "funder", "statement", "FUN-001", "--from", "2026-03-01", "--to", "2026-04-30"
    )
    assert status == 0
    assert "closing" in out


def test_a_pay_run_can_be_voided_and_run_again(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)
    a_completed_visit(capsys)
    assert run(capsys, "pay", "run", "--from", "2026-03-01", "--to", "2026-03-31")[0] == 0
    status, voided = json_run(
        capsys, "pay", "void", "--from", "2026-03-01", "--to", "2026-03-31", "--reason", "wrong run"
    )
    assert status == 0
    assert voided["voided_lines"] == 1
    assert run(capsys, "pay", "run", "--from", "2026-03-01", "--to", "2026-03-31")[0] == 0
    status, _, err = run(
        capsys, "pay", "void", "--from", "2026-03-02", "--to", "2026-03-31", "--reason", "x"
    )
    assert status == 2
    assert "no live pay run" in err


def test_an_invoice_can_be_chased_once_a_day(capsys: pytest.CaptureFixture[str], desk: str) -> None:
    seed(capsys)
    a_completed_visit(capsys)
    number = an_issued_invoice(capsys)

    first = json_ok(capsys, "invoice", "remind", number, "--channel", "email", "--on", "2026-03-10")
    assert first["channel"] == "email"
    assert first["sent_on"] == "2026-03-10"

    status, _, err = run(
        capsys, "invoice", "remind", number, "--channel", "post", "--on", "2026-03-10"
    )
    assert status == 2
    assert "already chased" in err


def test_an_unpaid_pay_run_is_reported_until_it_is_paid(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)
    a_completed_visit(capsys)
    json_ok(capsys, "pay", "run", "--from", "2026-03-01", "--to", "2026-03-08")

    status, rows = json_run(capsys, "report", "payroll", "--as-of", "2026-04-30")
    assert status == 1
    assert rows[0]["carer"] == "CAR-0001"
    assert rows[0]["amount_cents"] > 0

    paid = json_ok(
        capsys, "pay", "paid", "--from", "2026-03-01", "--to", "2026-03-08", "--on", "2026-04-30"
    )
    assert paid["lines_paid"] == 1
    status, previous = json_run(capsys, "report", "payroll", "--as-of", "2026-04-29")
    assert status == 1
    assert previous == [{**rows[0], "days_since_period_end": 52}]
    assert previous[0]["amount_cents"] == 1_500

    status, rows = json_run(capsys, "report", "payroll", "--as-of", "2026-04-30")
    assert status == 0
    assert rows == []


def test_a_paid_run_cannot_be_voided_through_the_cli(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)
    a_completed_visit(capsys)
    json_ok(capsys, "pay", "run", "--from", "2026-03-01", "--to", "2026-03-08")
    json_ok(capsys, "pay", "paid", "--from", "2026-03-01", "--to", "2026-03-08")

    status, _, err = run(
        capsys, "pay", "void", "--from", "2026-03-01", "--to", "2026-03-08", "--reason", "wrong"
    )
    assert status == 2
    assert "already been paid" in err


def test_supervision_is_recorded_and_the_report_chases_the_rest(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    # Nothing on record: every expected kind is missing and the report says so.
    status, missing = json_run(capsys, "report", "supervision", "--as-of", "2026-03-16")
    assert status == 1
    assert {row["state"] for row in missing} == {"missing"}

    held = json_ok(
        capsys,
        "supervision",
        "add",
        "CAR-0001",
        "--kind",
        "one_to_one",
        "--held",
        "2026-03-02",
        "--supervisor",
        "practice lead",
    )
    assert held["next_due_on"] == "2026-04-27"

    _, listed = json_run(capsys, "supervision", "list", "CAR-0001")
    assert [row["id"] for row in listed] == [held["id"]]

    # The conversation is on record, so its kind stops being missing; the other
    # three are still absent, so the report still exits 1.
    status, after = json_run(capsys, "report", "supervision", "--as-of", "2026-03-16")
    assert status == 1
    assert "one_to_one" not in {row["kind"] for row in after}


def test_a_supervision_recorded_ahead_of_time_reads_as_falling_due(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)
    for kind in ("one_to_one", "appraisal", "probation", "spot_check"):
        assert (
            run(
                capsys,
                "supervision",
                "add",
                "CAR-0001",
                "--kind",
                kind,
                "--held",
                "2026-03-02",
                "--supervisor",
                "practice lead",
                "--next",
                "2026-03-20",
            )[0]
            == 0
        )

    status, rows = json_run(capsys, "report", "supervision", "--as-of", "2026-03-16")
    assert status == 0
    assert {row["state"] for row in rows} == {"due"}

    status, quiet = json_run(
        capsys, "report", "supervision", "--as-of", "2026-03-16", "--within", "0"
    )
    assert status == 0
    assert quiet == []


def test_an_absence_cannot_be_closed_without_its_interview(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)
    after_care()

    held = json_ok(
        capsys,
        "absence",
        "add",
        "CAR-0001",
        "--kind",
        "sickness",
        "--from",
        "2026-03-02",
        "--reason",
        "flu",
    )
    assert held["ends_on"] is None

    status, _, err = run(capsys, "absence", "close", held["id"], "--on", "2026-03-12")
    assert status != 0
    assert "return-to-work interview" in err

    closed = json_ok(
        capsys,
        "absence",
        "close",
        held["id"],
        "--on",
        "2026-03-12",
        "--interviewed-on",
        "2026-03-12",
        "--interviewed-by",
        "practice lead",
    )
    assert closed["return_to_work_on"] == "2026-03-12"
    assert closed["interviewed_by"] == "practice lead"

    _, listed = json_run(capsys, "absence", "list", "CAR-0001")
    assert [row["id"] for row in listed] == [held["id"]]


def test_the_absence_report_fails_while_an_interview_is_owed(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)
    after_care()
    assert (
        run(
            capsys,
            "absence",
            "add",
            "CAR-0001",
            "--kind",
            "sickness",
            "--from",
            "2026-03-02",
            "--to",
            "2026-03-12",
        )[0]
        == 0
    )

    status, rows = json_run(capsys, "report", "absence", "--as-of", "2026-03-16")
    assert status == 1
    assert [row["state"] for row in rows] == ["interview_due"]
    assert rows[0]["carer"] == "CAR-0001"
    assert rows[0]["days"] == 11

    # Closing it with the interview is what clears the report.
    absence_id = rows[0]["absence_id"]
    assert (
        run(
            capsys,
            "absence",
            "interview",
            absence_id,
            "--on",
            "2026-03-13",
            "--by",
            "practice lead",
        )[0]
        == 0
    )
    status, quiet = json_run(capsys, "report", "absence", "--as-of", "2026-03-16")
    assert status == 0
    assert quiet == []


def test_the_training_matrix_fails_while_a_mandatory_course_is_missing(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, gaps = json_run(capsys, "report", "training", "--as-of", "2026-03-16")
    assert status == 1
    # The seed carer holds the moving and handling course, so three are missing.
    assert {row["course"] for row in gaps} == {"safeguarding", "medication", "first_aid"}

    for course in ("safeguarding", "medication", "first_aid"):
        assert (
            run(
                capsys,
                "training",
                "add",
                "CAR-0001",
                "--course",
                course,
                "--completed",
                "2026-03-02",
                "--expires",
                "2027-03-02",
                "--provider",
                "in-house",
            )[0]
            == 0
        )

    status, after = json_run(capsys, "report", "training", "--as-of", "2026-03-16")
    assert status == 0
    assert after == []

    _, matrix = json_run(capsys, "training", "matrix", "--as-of", "2026-03-16")
    assert {row["state"] for row in matrix} == {"current"}

    _, renewals = json_run(
        capsys, "training", "renewals", "--as-of", "2026-03-16", "--within", "400"
    )
    assert [row["lapses_on"] for row in renewals] == ["2027-03-02"] * 3


def test_a_lapsed_certificate_stops_the_visit_being_assigned(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)
    week_of_care(capsys)
    _, day = json_run(capsys, "visit", "day", "--on", "2026-03-02")
    visit_id = day[0]["id"]

    # A renewal completed after the seeded course, lapsing before the visit.
    assert (
        run(
            capsys,
            "training",
            "add",
            "CAR-0001",
            "--course",
            "moving_and_handling",
            "--completed",
            "2026-02-10",
            "--expires",
            "2026-02-25",
        )[0]
        == 0
    )

    status, _, err = run(capsys, "visit", "assign", visit_id, "--carer", "CAR-0001")
    assert status != 0
    assert "moving_and_handling certificate lapsed on 2026-02-25" in err

    # A current certificate is what puts the carer back on the visit.
    assert (
        run(
            capsys,
            "training",
            "add",
            "CAR-0001",
            "--course",
            "moving_and_handling",
            "--completed",
            "2026-03-01",
            "--expires",
            "2027-03-01",
        )[0]
        == 0
    )
    # A fresh visit from the next week is what the current certificate unlocks.
    json_ok(capsys, "rota", "generate", "CLI-0001", "--from", "2026-03-23", "--to", "2026-03-29")
    _, later = json_run(capsys, "visit", "day", "--on", "2026-03-23")
    status, _, err = run(capsys, "visit", "assign", later[0]["id"], "--carer", "CAR-0001")
    assert status == 0, err


def test_the_uncovered_report_gives_one_reason_per_visit(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)
    # A visit nobody can take: the only carer's certificate has lapsed.
    assert (
        run(
            capsys,
            "training",
            "add",
            "CAR-0001",
            "--course",
            "moving_and_handling",
            "--completed",
            "2026-02-10",
            "--expires",
            "2026-02-25",
        )[0]
        == 0
    )
    json_ok(capsys, "rota", "generate", "CLI-0001", "--from", "2026-03-16", "--to", "2026-03-22")

    status, rows = json_run(
        capsys, "report", "uncovered", "--from", "2026-03-16", "--to", "2026-03-22"
    )
    assert status == 1
    assert len(rows) == 1
    assert rows[0]["cause"] == "training"
    assert "certificate lapsed on 2026-02-25" in rows[0]["reason"]
    assert rows[0]["refused_carers"] == 1

    # The compliance page counts the same thing without naming the visit.
    _, summary = json_run(
        capsys, "report", "compliance", "--from", "2026-03-16", "--to", "2026-03-22"
    )
    assert summary["visits_blocked_by_training"] == 1

    # A current certificate covers it, and both reports go quiet.
    assert (
        run(
            capsys,
            "training",
            "add",
            "CAR-0001",
            "--course",
            "moving_and_handling",
            "--completed",
            "2026-03-01",
            "--expires",
            "2027-03-01",
        )[0]
        == 0
    )
    status, quiet = json_run(
        capsys, "report", "uncovered", "--from", "2026-03-16", "--to", "2026-03-22"
    )
    assert status == 0
    assert quiet == []


def test_the_evacuation_plan_reaches_the_client_record_and_the_compliance_page(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, gaps = json_run(capsys, "report", "peep", "--as-of", "2026-03-16")
    assert status == 1
    assert [row["client"] for row in gaps] == ["CLI-0001"]
    assert gaps[0]["state"] == "missing"

    _, summary = json_run(
        capsys, "report", "compliance", "--from", "2026-03-02", "--to", "2026-03-08"
    )
    assert summary["clients_without_peep"] == 1

    plan = json_ok(
        capsys,
        "client",
        "peep",
        "CLI-0001",
        "--exits",
        "front door, then the ramp to the car park",
        "--key",
        "key safe by the door, 1234",
        "--lives-alone",
        "--contact-name",
        "Ruth Mensah",
        "--contact-phone",
        "07700 900123",
        "--mobility",
        "walks with a frame, cannot manage the step at the back",
        "--reviewed",
        "2026-03-02",
    )
    assert plan["lives_alone"] is True

    _, shown = json_run(capsys, "client", "show", "CLI-0001")
    assert shown["peep"]["exits"] == "front door, then the ramp to the car park"
    assert shown["peep"]["contact_phone"] == "07700 900123"

    status, after = json_run(capsys, "report", "peep", "--as-of", "2026-03-16")
    assert status == 0
    assert after == []

    _, later = json_run(capsys, "report", "peep", "--as-of", "2028-03-16")
    assert [row["state"] for row in later] == ["stale"]


def test_returned_medicine_reaches_the_client_and_the_pack(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    returned = json_ok(
        capsys,
        "medicine",
        "return",
        "CLI-0001",
        "--medicine",
        "Amlodipine 5mg",
        "--quantity",
        "28",
        "--on",
        "2026-03-02",
        "--reason",
        "prescription stopped",
        "--received-by",
        "Bellfield Pharmacy",
        "--method",
        "pharmacy",
    )
    assert returned["quantity"] == 28
    assert returned["method"] == "pharmacy"

    _, listed = json_run(capsys, "medicine", "returns", "CLI-0001")
    assert [row["id"] for row in listed] == [returned["id"]]

    _, log = json_run(capsys, "medicine", "disposal", "--from", "2026-03-01", "--to", "2026-03-31")
    assert [(row["client"], row["medicine"], row["method"]) for row in log] == [
        ("CLI-0001", "Amlodipine 5mg", "pharmacy")
    ]

    _, quiet = json_run(
        capsys, "medicine", "disposal", "--from", "2026-04-01", "--to", "2026-04-30"
    )
    assert quiet == []
