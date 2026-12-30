"""The inspection pack: what lands in the directory, and what refuses to.

The pack is the one place where the tool writes a set of files a person keeps.
So the tests here care about three things a CSV on disk can get wrong: a value
with a comma or a quote in it, a manifest that no longer matches its files, and
a directory that already holds somebody else's pack.
"""

from __future__ import annotations

import csv
import hashlib
import io
import json
from datetime import date, datetime, timezone
from pathlib import Path

import pytest

from rotessa import pack
from rotessa.clock import FrozenClock
from rotessa.domain import contacts, reminders, status
from rotessa.domain import incidents as incident_service
from rotessa.domain import medication as med_service
from rotessa.errors import InputError
from rotessa.specs.enums import IncidentCategory, IncidentSeverity, MedRoute
from rotessa.store.database import Database
from tests.factories import a_visit, seed_desk

CLOCK = FrozenClock(datetime(2026, 3, 16, 9, 0, tzinfo=timezone.utc))
MONDAY = date(2026, 3, 2)
SUNDAY = date(2026, 3, 8)


@pytest.fixture
def desk(database: Database) -> Database:
    seed_desk(database, CLOCK.now())
    return database


def read_csv(path: Path) -> list[list[str]]:
    return list(csv.reader(io.StringIO(path.read_text(encoding="utf-8"))))


def test_the_pack_holds_one_file_per_page(desk: Database, tmp_path: Path) -> None:
    manifest = pack.write(
        pack.build(desk, start=MONDAY, end=SUNDAY),
        tmp_path / "pack",
        start=MONDAY,
        end=SUNDAY,
    )

    document = json.loads(manifest.read_text(encoding="utf-8"))
    assert [entry["name"] for entry in document["files"]] == [
        "compliance.csv",
        "clients.csv",
        "cover.csv",
        "missed.csv",
        "medication.csv",
        "incidents.csv",
        "incident_actions.csv",
        "notes.csv",
        "risks.csv",
        "pauses.csv",
        "complaints.csv",
        "pay_lines.csv",
        "reminders.csv",
        "clearances.csv",
        "absences.csv",
        "trainings.csv",
        "medicine_returns.csv",
        "supervisions.csv",
    ]
    assert document["period_start"] == "2026-03-02"
    assert document["schema_version"] >= 1


def test_the_manifest_hash_matches_the_bytes_on_disk(desk: Database, tmp_path: Path) -> None:
    directory = tmp_path / "pack"
    manifest = pack.write(
        pack.build(desk, start=MONDAY, end=SUNDAY), directory, start=MONDAY, end=SUNDAY
    )

    document = json.loads(manifest.read_text(encoding="utf-8"))
    for entry in document["files"]:
        payload = (directory / entry["name"]).read_bytes()
        assert hashlib.sha256(payload).hexdigest() == entry["sha256"]
        assert entry["bytes"] == len(payload)


def test_a_summary_with_a_comma_survives_the_round_trip(desk: Database, tmp_path: Path) -> None:
    incident_service.report(
        desk,
        CLOCK,
        client_id="cli_1",
        category=IncidentCategory.FALL,
        severity=IncidentSeverity.HIGH,
        summary='slipped in the bathroom, "no injury" reported by the neighbour',
        occurred_on=MONDAY,
        actor="carer",
    )

    directory = tmp_path / "pack"
    pack.write(pack.build(desk, start=MONDAY, end=SUNDAY), directory, start=MONDAY, end=SUNDAY)

    rows = read_csv(directory / "incidents.csv")
    assert rows[1][4] == 'slipped in the bathroom, "no injury" reported by the neighbour'


def test_a_lapsed_clearance_reaches_the_pack(desk: Database, tmp_path: Path) -> None:
    from rotessa.domain import credentials as credential_service
    from rotessa.specs.enums import CredentialKind

    credential_service.record(
        desk,
        CLOCK,
        carer_id="car_1",
        kind=CredentialKind.DBS,
        issued_on=date(2024, 1, 10),
        expires_on=date(2026, 3, 1),
        actor="manager",
    )

    directory = tmp_path / "pack"
    pack.write(pack.build(desk, start=MONDAY, end=SUNDAY), directory, start=MONDAY, end=SUNDAY)

    rows = read_csv(directory / "clearances.csv")
    assert rows[1][:2] == ["CAR-001", "dbs"]
    assert rows[1][5] == "expired"


def test_the_compliance_page_carries_the_period_totals(desk: Database, tmp_path: Path) -> None:
    med_service.prescribe(
        desk,
        CLOCK,
        client_id="cli_1",
        name="Paracetamol",
        dose="1 tablet",
        route=MedRoute.ORAL,
        due_minute=9 * 60,
        starts_on=MONDAY,
        actor="nurse",
    )

    directory = tmp_path / "pack"
    pack.write(pack.build(desk, start=MONDAY, end=SUNDAY), directory, start=MONDAY, end=SUNDAY)

    figures = dict(read_csv(directory / "compliance.csv")[1:])
    assert figures["period_start"] == "2026-03-02"
    assert figures["doses_due"] == "7"


def test_an_empty_directory_is_filled_and_a_used_one_is_refused(
    desk: Database, tmp_path: Path
) -> None:
    directory = tmp_path / "pack"
    pack.write(pack.build(desk, start=MONDAY, end=SUNDAY), directory, start=MONDAY, end=SUNDAY)

    with pytest.raises(InputError) as caught:
        pack.write(pack.build(desk, start=MONDAY, end=SUNDAY), directory, start=MONDAY, end=SUNDAY)

    assert "not empty" in str(caught.value)


def test_force_replaces_the_files_in_a_used_directory(desk: Database, tmp_path: Path) -> None:
    directory = tmp_path / "pack"
    pack.write(pack.build(desk, start=MONDAY, end=SUNDAY), directory, start=MONDAY, end=SUNDAY)
    (directory / "stray.txt").write_text("someone else's note", encoding="utf-8")

    manifest = pack.write(
        pack.build(desk, start=MONDAY, end=SUNDAY),
        directory,
        start=MONDAY,
        end=SUNDAY,
        force=True,
    )

    assert manifest.exists()
    assert (directory / "stray.txt").exists()


def test_a_file_where_the_directory_should_be_is_refused(desk: Database, tmp_path: Path) -> None:
    destination = tmp_path / "pack"
    destination.write_text("not a directory", encoding="utf-8")

    with pytest.raises(InputError) as caught:
        pack.write(
            pack.build(desk, start=MONDAY, end=SUNDAY), destination, start=MONDAY, end=SUNDAY
        )

    assert "not a directory" in str(caught.value)


def test_a_period_that_runs_backwards_is_refused(desk: Database) -> None:
    with pytest.raises(InputError) as caught:
        pack.build(desk, start=SUNDAY, end=MONDAY)

    assert "ends before it starts" in str(caught.value)


def test_a_pause_and_a_reminder_reach_the_pack(desk: Database, tmp_path: Path) -> None:
    from rotessa.domain import billing, pauses
    from rotessa.specs.enums import ReminderChannel, VisitState

    a_visit(desk, CLOCK.now(), day_on=MONDAY, state=VisitState.COMPLETED)
    pauses.pause(
        desk,
        CLOCK,
        client_id="cli_1",
        starts_on=MONDAY,
        ends_on=SUNDAY,
        reason="admitted to St James",
        actor="manager",
    )
    invoice = billing.build_invoice(
        desk,
        CLOCK,
        funder_reference="FUN-001",
        period_start=MONDAY,
        period_end=SUNDAY,
        actor="billing",
    )
    billing.issue_invoice(desk, CLOCK, number=invoice.number, actor="billing", issued_on=MONDAY)
    reminders.remind(
        desk,
        CLOCK,
        number=invoice.number,
        channel=ReminderChannel.EMAIL,
        sent_on=MONDAY,
        actor="billing",
    )

    directory = tmp_path / "pack"
    pack.write(pack.build(desk, start=MONDAY, end=SUNDAY), directory, start=MONDAY, end=SUNDAY)

    assert read_csv(directory / "pauses.csv")[1][3] == "admitted to St James"
    assert read_csv(directory / "reminders.csv")[1][2] == "email"


def test_the_client_page_carries_the_door_note_and_the_emergency_contact(
    desk: Database, tmp_path: Path
) -> None:

    status.set_access(
        desk,
        CLOCK,
        client_id="cli_1",
        access_notes="key safe behind the bin store",
        pets="Bramble",
        actor="coordinator",
    )
    contacts.add_contact(
        desk,
        CLOCK,
        client_id="cli_1",
        name="Ruth Mensah",
        telephone="07700 900123",
        relationship="daughter",
        is_emergency=True,
        actor="coordinator",
    )

    directory = tmp_path / "pack"
    pack.write(pack.build(desk, start=MONDAY, end=SUNDAY), directory, start=MONDAY, end=SUNDAY)

    rows = read_csv(directory / "clients.csv")
    assert rows[0][0] == "reference"
    assert rows[1][0] == "CLI-0001"
    assert rows[1][4] == "key safe behind the bin store"
    assert rows[1][6] == "Ruth Mensah"
    assert rows[1][7] == "07700 900123"


def test_the_incident_pages_carry_the_state_and_the_follow_up(
    desk: Database, tmp_path: Path
) -> None:
    from rotessa.domain import incidents as incident_service
    from rotessa.specs.enums import IncidentCategory, IncidentSeverity

    incident = incident_service.report(
        desk,
        CLOCK,
        client_id="cli_1",
        category=IncidentCategory.FALL,
        severity=IncidentSeverity.HIGH,
        summary="found beside the bed, no injury",
        occurred_on=MONDAY,
        actor="carer",
    )
    incident_service.add_action(
        desk,
        CLOCK,
        incident_id=incident.id,
        description="review the night-time check",
        owner="coordinator",
        due_on=MONDAY.replace(day=9),
        actor="manager",
    )

    directory = tmp_path / "pack"
    pack.write(pack.build(desk, start=MONDAY, end=SUNDAY), directory, start=MONDAY, end=SUNDAY)

    incidents = read_csv(directory / "incidents.csv")
    assert incidents[1][7] == "open"
    actions = read_csv(directory / "incident_actions.csv")
    assert actions[1][2] == "coordinator"
    assert actions[1][3] == "2026-03-09"
    assert actions[1][4] == ""


def test_a_complaint_reaches_the_pack(desk: Database, tmp_path: Path) -> None:
    from rotessa.domain import complaints

    complaints.record(
        desk,
        CLOCK,
        reference="CMP-001",
        raised_by="Ruth Mensah",
        summary="the carer arrived late and did not ring",
        received_on=MONDAY,
        actor="coordinator",
    )

    directory = tmp_path / "pack"
    pack.write(pack.build(desk, start=MONDAY, end=SUNDAY), directory, start=MONDAY, end=SUNDAY)

    rows = read_csv(directory / "complaints.csv")
    assert rows[1][0] == "CMP-001"
    assert rows[1][3] == "open"


def test_a_paid_run_reaches_the_pack(desk: Database, tmp_path: Path) -> None:
    from rotessa.domain import payroll
    from rotessa.specs.enums import VisitState

    a_visit(desk, CLOCK.now(), day_on=MONDAY, state=VisitState.COMPLETED)
    payroll.run_pay(desk, CLOCK, period_start=MONDAY, period_end=SUNDAY, actor="billing")
    payroll.mark_paid(
        desk,
        CLOCK,
        period_start=MONDAY,
        period_end=SUNDAY,
        actor="manager",
        paid_on=SUNDAY.replace(day=9),
        reference="BACS-1",
    )

    directory = tmp_path / "pack"
    pack.write(pack.build(desk, start=MONDAY, end=SUNDAY), directory, start=MONDAY, end=SUNDAY)

    rows = read_csv(directory / "pay_lines.csv")
    assert rows[1][0] == "2026-03-02"
    assert rows[1][5] == "2026-03-09"
