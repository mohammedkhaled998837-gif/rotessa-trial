"""A whole working day at the agency, from the rota to the closed books.

Every other test in this suite proves one rule. This one proves the day: the same
care, counted by the rota, by the invoice and by the pay run, has to come out as the
same number three times, and the day has to be the operator's day and not UTC's.

The desk it seeds is a real one: two funders, three clients, two carers, rates in
pounds, a plan with a visit on each weekday, a medicine round, an incident with an
action, a complaint that is answered inside its timescale, one invoice settled in
full and one pay run paid out.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

import pytest

from rotessa.clock import FrozenClock, day_of
from rotessa.domain import (
    billing_hours,
    carer_cost,
    client_billing,
    invoice_line_over_total,
    payment_over_invoice,
    visit_completed_no_minutes,
    visit_duration_mismatch,
)
from rotessa.specs.enums import (
    AbsenceKind,
    CarerStatus,
    ClientStatus,
    ComplaintState,
    CredentialKind,
    EmploymentType,
    FunderStatus,
    IncidentCategory,
    IncidentSeverity,
    IncidentState,
    InvoiceState,
    MedOutcome,
    MedRoute,
    MedStatus,
    PaymentMethod,
    PlanState,
    VisitState,
)
from rotessa.store import absences as absence_store
from rotessa.store import billing as billing_store
from rotessa.store import carers as carer_store
from rotessa.store import complaints as complaint_store
from rotessa.store import credentials as credential_store
from rotessa.store import incidents as incident_store
from rotessa.store import medication as medication_store
from rotessa.store import notes as note_store
from rotessa.store import parties as party_store
from rotessa.store import pay_lines as pay_line_store
from rotessa.store import payments as payment_store
from rotessa.store import plans as plan_store
from rotessa.store import visits as visit_store
from rotessa.store.database import Database
from rotessa.store.records import (
    Absence,
    CarePlan,
    Carer,
    CarerCredential,
    Client,
    Complaint,
    Funder,
    Incident,
    IncidentAction,
    Invoice,
    InvoiceLine,
    Medication,
    MedicationEvent,
    PayLine,
    Payment,
    PlanVisit,
    Visit,
    VisitNote,
)

#: The operator works in Cairo, so the day turns over two hours before UTC does.
OPERATOR_ZONE = timezone(timedelta(hours=2))
CLOCK = FrozenClock(datetime(2026, 3, 16, 9, 0, tzinfo=OPERATOR_ZONE), OPERATOR_ZONE)

#: The day being worked, and the one after it.
MONDAY = date(2026, 3, 16)
TUESDAY = date(2026, 3, 17)

FUNDER_ID = "fun_014"
SECOND_FUNDER_ID = "fun_015"
MABEL = "cli_0101"
ARTHUR = "cli_0102"
DOREEN = "cli_0103"
GRACE = "car_0201"
TOM = "car_0202"

FUNDER_RATE = 2_450
CARER_RATE = 1_280


def a_funder(database: Database, *, funder_id: str, reference: str, name: str) -> None:
    """One funder contract, priced by the hour and paying on thirty days."""
    party_store.insert_funder(
        database,
        Funder(
            id=funder_id,
            reference=reference,
            name=name,
            hourly_rate_cents=FUNDER_RATE,
            funded_minutes_per_week=4_200,
            payment_terms_days=30,
            status=FunderStatus.ACTIVE,
            arrears_limit_cents=250_000,
            retained_bp=0,
            created_at=CLOCK.now(),
            updated_at=CLOCK.now(),
        ),
    )


def a_client(
    database: Database, *, client_id: str, reference: str, name: str, funder_id: str
) -> None:
    """One client on a funder's contract, with an address the carers can find."""
    party_store.insert_client(
        database,
        Client(
            id=client_id,
            reference=reference,
            name=name,
            funder_id=funder_id,
            address_line1=f"{len(name)} Marine Parade",
            city="Brighton",
            postcode="BN2 1TL",
            telephone="01273 555010",
            risk_flags="",
            status=ClientStatus.ACTIVE,
            created_at=CLOCK.now(),
            updated_at=CLOCK.now(),
            access_notes="key safe by the side door",
            pets="one cat, friendly",
        ),
    )


def a_carer(database: Database, *, carer_id: str, reference: str, name: str, minutes: int) -> None:
    """One employed carer, contracted for a week and paid by the hour."""
    carer_store.insert(
        database,
        Carer(
            id=carer_id,
            reference=reference,
            name=name,
            employment_type=EmploymentType.EMPLOYED,
            contracted_minutes_per_week=minutes,
            pay_rate_cents=CARER_RATE,
            status=CarerStatus.ACTIVE,
            created_at=CLOCK.now(),
            updated_at=CLOCK.now(),
        ),
    )


def a_plan(database: Database, *, plan_id: str, client_id: str, weekday: int) -> CarePlan:
    """One active plan with a single weekday visit on it."""
    plan = CarePlan(
        id=plan_id,
        client_id=client_id,
        version=1,
        state=PlanState.ACTIVE,
        starts_on=date(2026, 1, 5),
        ends_on=None,
        review_due_on=date(2026, 6, 1),
        created_at=CLOCK.now(),
        created_by="coordinator",
    )
    plan_store.insert_plan(database, plan)
    plan_store.insert_plan_visit(
        database,
        PlanVisit(
            id=f"plv_{plan_id}",
            care_plan_id=plan_id,
            weekday=weekday,
            window_start_minute=9 * 60,
            window_end_minute=10 * 60,
            duration_minutes=60,
            required_skill=None,
            task="personal care",
        ),
    )
    return plan


def the_day_visit(
    database: Database,
    *,
    visit_id: str,
    client_id: str,
    plan_id: str,
    carer_id: str,
    on: date,
    start_minute: int,
    minutes: int,
    delivered: int,
) -> Visit:
    """One visit worked on the day: assigned, started, completed, with its minutes."""
    started = datetime(on.year, on.month, on.day, tzinfo=OPERATOR_ZONE) + timedelta(
        minutes=start_minute
    )
    visit = Visit(
        id=visit_id,
        client_id=client_id,
        plan_visit_id=f"plv_{plan_id}",
        carer_id=carer_id,
        visit_date=on,
        window_start_minute=start_minute,
        window_end_minute=start_minute + minutes,
        duration_minutes=minutes,
        task="personal care",
        required_skill=None,
        state=VisitState.COMPLETED,
        started_at=started,
        completed_at=started + timedelta(minutes=delivered),
        minutes_delivered=delivered,
        outcome_note=None,
        created_at=CLOCK.now(),
        updated_at=CLOCK.now(),
    )
    visit_store.insert(database, visit)
    note_store.insert(
        database,
        VisitNote(
            id=f"note_{visit_id}",
            visit_id=visit_id,
            note="washed and dressed, breakfast taken, no concerns",
            recorded_at=started + timedelta(minutes=delivered + 2),
            recorded_by="carer",
        ),
    )
    return visit


def a_medicine(database: Database, *, client_id: str) -> None:
    """One morning medicine, and the round that was given on the day."""
    medication_store.insert_medication(
        database,
        Medication(
            id="med_0101",
            client_id=client_id,
            name="ramipril",
            dose="5mg",
            route=MedRoute.ORAL,
            due_minute=8 * 60,
            starts_on=date(2026, 1, 5),
            ends_on=None,
            instructions="with breakfast",
            status=MedStatus.ACTIVE,
            created_at=CLOCK.now(),
            updated_at=CLOCK.now(),
        ),
    )
    medication_store.insert_event(
        database,
        MedicationEvent(
            id="mde_0101",
            medication_id="med_0101",
            client_id=client_id,
            visit_id=None,
            due_on=MONDAY,
            outcome=MedOutcome.GIVEN,
            note="taken with porridge",
            recorded_at=CLOCK.now(),
            recorded_by="carer",
        ),
    )


def the_incident(database: Database, *, client_id: str, visit_id: str) -> None:
    """One fall, with the action it promised, closed the same week."""
    incident_store.insert(
        database,
        Incident(
            id="inc_0101",
            client_id=client_id,
            visit_id=visit_id,
            occurred_on=MONDAY,
            category=IncidentCategory.FALL,
            severity=IncidentSeverity.HIGH,
            summary="found on the floor beside the bed, no injury",
            action_taken="helped up, called the daughter and the district nurse",
            reported_by="carer",
            created_at=CLOCK.now(),
            state=IncidentState.CLOSED,
            closed_on=TUESDAY,
            closed_by="coordinator",
        ),
    )
    incident_store.insert_action(
        database,
        IncidentAction(
            id="ina_0101",
            incident_id="inc_0101",
            description="fit a second grab rail in the bedroom",
            owner="coordinator",
            due_on=date(2026, 3, 23),
            done_on=None,
            done_by=None,
            created_at=CLOCK.now(),
            created_by="coordinator",
        ),
    )


def the_complaint(database: Database, *, client_id: str) -> None:
    """One complaint, acknowledged the next day and closed inside the timescale."""
    complaint_store.insert(
        database,
        Complaint(
            id="cmp_0101",
            reference="CMP-0101",
            client_id=client_id,
            raised_by="daughter",
            received_on=MONDAY,
            summary="the carer was twenty minutes late on Friday",
            acknowledged_on=TUESDAY,
            responded_on=date(2026, 3, 19),
            closed_on=date(2026, 3, 20),
            outcome="apology, the round was moved to the earlier slot",
            state=ComplaintState.CLOSED,
            created_at=CLOCK.now(),
            created_by="coordinator",
        ),
    )


def the_absence(database: Database, *, carer_id: str) -> None:
    """One day of sickness, talked through on the return."""
    absence_store.insert(
        database,
        Absence(
            id="abs_0201",
            carer_id=carer_id,
            kind=AbsenceKind.SICKNESS,
            starts_on=date(2026, 3, 12),
            ends_on=date(2026, 3, 13),
            reason="flu",
            return_to_work_on=date(2026, 3, 16),
            interviewed_by="coordinator",
            interview_notes="phoned on the Monday, fit to return",
            created_at=CLOCK.now(),
            created_by="coordinator",
        ),
    )


def the_clearance(database: Database, *, carer_id: str) -> None:
    """One DBS certificate, current for another year."""
    credential_store.insert(
        database,
        CarerCredential(
            id="crd_0201",
            carer_id=carer_id,
            kind=CredentialKind.DBS,
            reference="DBS-100201",
            issued_on=date(2025, 9, 1),
            expires_on=date(2027, 9, 1),
            note="",
            created_at=CLOCK.now(),
            created_by="coordinator",
        ),
    )


def the_invoice(
    database: Database, *, visits: list[Visit], period_start: date, period_end: date
) -> Invoice:
    """The fortnight's invoice, built from the minutes the carers delivered."""
    by_client: dict[str, list[Visit]] = {}
    for visit in visits:
        by_client.setdefault(visit.client_id, []).append(visit)
    minutes = sum(visit.minutes_delivered or 0 for visit in visits)
    subtotal = sum(
        round(sum(visit.minutes_delivered or 0 for visit in group) * FUNDER_RATE / 60)
        for group in by_client.values()
    )
    invoice = Invoice(
        id="inv_0101",
        number="INV-0101",
        funder_id=FUNDER_ID,
        period_start=period_start,
        period_end=period_end,
        state=InvoiceState.ISSUED,
        issued_on=period_end + timedelta(days=1),
        due_on=period_end + timedelta(days=31),
        minutes_billed=minutes,
        subtotal_cents=subtotal,
        tax_cents=0,
        total_cents=subtotal,
        credited_cents=0,
        retained_cents=0,
        created_at=CLOCK.now(),
        updated_at=CLOCK.now(),
    )
    billing_store.insert_invoice(database, invoice)
    references = {MABEL: "CLI-0101", ARTHUR: "CLI-0102", DOREEN: "CLI-0103"}
    for position, (client_id, client_visits) in enumerate(sorted(by_client.items())):
        client_minutes = sum(visit.minutes_delivered or 0 for visit in client_visits)
        billing_store.add_line(
            database,
            InvoiceLine(
                id=f"lin_010{position}",
                invoice_id=invoice.id,
                position=position,
                client_reference=references[client_id],
                description="home care, personal care",
                visits=len(client_visits),
                minutes=client_minutes,
                rate_cents=FUNDER_RATE,
                amount_cents=round(client_minutes * FUNDER_RATE / 60),
                funded=True,
            ),
        )
    return invoice


def the_payment(database: Database, *, invoice: Invoice) -> None:
    """The funder pays the invoice in full, thirty days on."""
    payment_store.record_payment(
        database,
        Payment(
            id="pay_0101",
            invoice_id=invoice.id,
            amount_cents=invoice.total_cents,
            received_on=invoice.due_on or invoice.period_end,
            method=PaymentMethod.BANK_TRANSFER,
            reference="BACS-77104",
            actor="coordinator",
            created_at=CLOCK.now(),
        ),
    )


def the_pay_run(
    database: Database, *, visits: list[Visit], period_start: date, period_end: date
) -> PayLine:
    """The carer's pay line for the same fortnight, from the same minutes."""
    minutes = sum(visit.minutes_delivered or 0 for visit in visits)
    line = PayLine(
        id="pyl_0201",
        carer_id=GRACE,
        period_start=period_start,
        period_end=period_end,
        visits=len(visits),
        minutes=minutes,
        amount_cents=round(minutes * CARER_RATE / 60),
        created_at=CLOCK.now(),
        created_by="coordinator",
    )
    pay_line_store.insert_pay_line(database, line)
    pay_line_store.mark_paid(
        database,
        period_start=period_start,
        period_end=period_end,
        paid_on=period_end + timedelta(days=3),
        paid_by="coordinator",
        reference="BACS-77105",
    )
    return line


@pytest.fixture(name="worked_day")
def fixture_worked_day(database: Database) -> dict[str, object]:
    """A real desk and one worked day on it, left in the database for the tests."""
    a_funder(database, funder_id=FUNDER_ID, reference="FUN-014", name="Adur District")
    a_funder(database, funder_id=SECOND_FUNDER_ID, reference="FUN-015", name="East Sussex")
    a_client(
        database,
        client_id=MABEL,
        reference="CLI-0101",
        name="Mabel Hargreaves",
        funder_id=FUNDER_ID,
    )
    a_client(
        database, client_id=ARTHUR, reference="CLI-0102", name="Arthur Bell", funder_id=FUNDER_ID
    )
    a_client(
        database,
        client_id=DOREEN,
        reference="CLI-0103",
        name="Doreen Pike",
        funder_id=SECOND_FUNDER_ID,
    )
    a_carer(database, carer_id=GRACE, reference="CAR-0201", name="Grace Okonjo", minutes=2_100)
    a_carer(database, carer_id=TOM, reference="CAR-0202", name="Tom Whelan", minutes=1_800)
    a_plan(database, plan_id="pln_0101", client_id=MABEL, weekday=MONDAY.weekday())
    a_plan(database, plan_id="pln_0102", client_id=ARTHUR, weekday=MONDAY.weekday())
    the_absence(database, carer_id=GRACE)
    the_clearance(database, carer_id=GRACE)
    a_medicine(database, client_id=MABEL)

    visits = [
        the_day_visit(
            database,
            visit_id="vis_0101",
            client_id=MABEL,
            plan_id="pln_0101",
            carer_id=GRACE,
            on=MONDAY,
            start_minute=9 * 60,
            minutes=60,
            delivered=60,
        ),
        the_day_visit(
            database,
            visit_id="vis_0102",
            client_id=ARTHUR,
            plan_id="pln_0102",
            carer_id=GRACE,
            on=MONDAY,
            start_minute=11 * 60,
            minutes=30,
            delivered=30,
        ),
        the_day_visit(
            database,
            visit_id="vis_0103",
            client_id=MABEL,
            plan_id="pln_0101",
            carer_id=TOM,
            on=TUESDAY,
            start_minute=9 * 60,
            minutes=60,
            delivered=45,
        ),
    ]
    the_incident(database, client_id=MABEL, visit_id="vis_0101")
    the_complaint(database, client_id=ARTHUR)
    todays = [visit for visit in visits if visit.visit_date == MONDAY]
    invoice = the_invoice(database, visits=todays, period_start=MONDAY, period_end=MONDAY)
    the_payment(database, invoice=invoice)
    pay_line = the_pay_run(database, visits=todays, period_start=MONDAY, period_end=MONDAY)
    return {"visits": visits, "todays": todays, "invoice": invoice, "pay_line": pay_line}


def test_the_same_minutes_come_out_of_the_rota_the_invoice_and_the_pay_run(
    database: Database, worked_day: dict[str, object]
) -> None:
    todays = worked_day["todays"]
    invoice = worked_day["invoice"]
    pay_line = worked_day["pay_line"]
    assert (
        isinstance(todays, list) and isinstance(invoice, Invoice) and isinstance(pay_line, PayLine)
    )

    rota_minutes = sum(visit.minutes_delivered or 0 for visit in todays)
    lines = billing_store.lines_for(database, invoice.id)
    hours = billing_hours.billing_hours(database, start=MONDAY, end=MONDAY)

    assert invoice.minutes_billed == rota_minutes == 90
    assert sum(line.minutes for line in lines) == rota_minutes
    assert invoice.total_cents == sum(line.amount_cents for line in lines)
    assert pay_line.minutes == rota_minutes
    assert pay_line.amount_cents == round(rota_minutes * CARER_RATE / 60)
    assert hours.months, "the month the day falls in is billed"


def test_every_surface_that_reads_the_day_agrees_on_its_length(
    database: Database, worked_day: dict[str, object]
) -> None:
    todays = worked_day["todays"]
    assert isinstance(todays, list)

    delivered = sum(visit.minutes_delivered or 0 for visit in todays)
    costed = {
        row.carer_reference: row
        for row in carer_cost.carer_cost(database, start=MONDAY, end=MONDAY)
    }
    # The day's invoice goes out the morning after, so the billing view is asked for both days.
    billed = client_billing.client_billing(database, start=MONDAY, end=TUESDAY)

    assert costed["CAR-0201"].delivered_minutes == delivered
    assert costed["CAR-0201"].visits == len(todays)
    assert sum(row.minutes for row in billed.clients) == delivered
    assert sum(row.lines for row in billed.clients) == len(todays)


def test_the_books_close_with_nothing_left_contradicting_itself(
    database: Database, worked_day: dict[str, object]
) -> None:
    assert (
        invoice_line_over_total.invoice_line_over_total(database, start=MONDAY, end=TUESDAY).rows
        == ()
    )
    assert payment_over_invoice.payment_over_invoice(database, start=MONDAY, end=MONDAY).rows == ()
    assert (
        visit_completed_no_minutes.visit_completed_no_minutes(
            database, start=MONDAY, end=TUESDAY
        ).rows
        == ()
    )
    assert (
        visit_duration_mismatch.visit_duration_mismatch(database, start=MONDAY, end=TUESDAY).rows
        == ()
    )


def test_the_day_is_the_operators_day_and_not_utc_s(
    database: Database, worked_day: dict[str, object]
) -> None:
    late = datetime(2026, 3, 16, 23, 30, tzinfo=OPERATOR_ZONE)
    early = datetime(2026, 3, 17, 0, 10, tzinfo=OPERATOR_ZONE)

    assert day_of(late, zone=OPERATOR_ZONE) == MONDAY
    assert day_of(early, zone=OPERATOR_ZONE) == TUESDAY
    assert day_of(late.astimezone(timezone.utc), zone=OPERATOR_ZONE) == MONDAY
    assert day_of(early.astimezone(timezone.utc), zone=OPERATOR_ZONE) == TUESDAY

    monday = visit_store.between(database, start=MONDAY, end=MONDAY)
    tuesday = visit_store.between(database, start=TUESDAY, end=TUESDAY)

    assert [visit.id for visit in monday] == ["vis_0101", "vis_0102"]
    assert [visit.id for visit in tuesday] == ["vis_0103"]


def test_the_records_the_day_leaves_behind_all_hold_together(
    database: Database, worked_day: dict[str, object]
) -> None:
    invoice = worked_day["invoice"]
    assert isinstance(invoice, Invoice)

    assert complaint_store.find(database, "CMP-0101") is not None
    assert [note.note for note in note_store.for_visit(database, "vis_0101")]
    assert medication_store.events_on(database, MONDAY)
    incident = incident_store.get(database, "inc_0101")
    assert incident.closed_on is not None
    assert incident_store.actions_for(database, "inc_0101")
    assert invoice.total_cents == sum(
        payment.amount_cents for payment in payment_store.payments_for(database, invoice.id)
    )
