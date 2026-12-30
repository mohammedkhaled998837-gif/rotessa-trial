"""The care itself: visits, medication, incidents, risks and supervision."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime

from rotessa.specs.enums import (
    AbsenceKind,
    ComplaintState,
    CredentialKind,
    IncidentCategory,
    IncidentSeverity,
    IncidentState,
    MedOutcome,
    MedRoute,
    MedStatus,
    ReturnMethod,
    RiskKind,
    RiskLevel,
    SupervisionKind,
    TrainingCourse,
    VisitState,
)
from rotessa.store.records._people import format_minute


@dataclass(frozen=True, slots=True)
class ClientRisk:
    """One assessed risk, with the day it was assessed and the day it is reviewed."""

    id: str
    client_id: str
    kind: RiskKind
    level: RiskLevel
    assessment: str
    assessed_on: date
    review_due_on: date
    created_at: datetime
    created_by: str


@dataclass(frozen=True, slots=True)
class Supervision:
    """One supervision conversation with a carer, and the day the next is due."""

    id: str
    carer_id: str
    kind: SupervisionKind
    held_on: date
    supervisor: str
    notes: str
    next_due_on: date
    created_at: datetime
    created_by: str


@dataclass(frozen=True, slots=True)
class MedicineReturn:
    """Stock that came back, and where it went."""

    id: str
    client_id: str
    medication_id: str | None
    medicine: str
    quantity: int
    unit: str
    returned_on: date
    reason: str
    received_by: str
    method: ReturnMethod
    created_at: datetime
    created_by: str


@dataclass(frozen=True, slots=True)
class Training:
    """A course a carer completed, and the day the certificate stops counting."""

    id: str
    carer_id: str
    course: TrainingCourse
    completed_on: date
    expires_on: date | None
    provider: str
    reference: str
    created_at: datetime
    created_by: str

    def days_left(self, *, as_of: date) -> int | None:
        """Days until it lapses, or None when the course does not lapse."""
        if self.expires_on is None:
            return None
        return (self.expires_on - as_of).days


@dataclass(frozen=True, slots=True)
class Absence:
    """A stretch a carer was away, and the day somebody talked to them about it."""

    id: str
    carer_id: str
    kind: AbsenceKind
    starts_on: date
    ends_on: date | None
    reason: str
    return_to_work_on: date | None
    interviewed_by: str
    interview_notes: str
    created_at: datetime
    created_by: str

    @property
    def is_open(self) -> bool:
        return self.ends_on is None

    def days(self, *, as_of: date) -> int:
        """How long the carer has been or was away, counted inclusively."""
        last = self.ends_on or as_of
        return max((last - self.starts_on).days + 1, 0)


@dataclass(frozen=True, slots=True)
class Complaint:
    """A complaint, and the days that decide whether it was handled in time."""

    id: str
    reference: str
    client_id: str | None
    raised_by: str
    received_on: date
    summary: str
    acknowledged_on: date | None
    responded_on: date | None
    closed_on: date | None
    outcome: str
    state: ComplaintState
    created_at: datetime
    created_by: str


@dataclass(frozen=True, slots=True)
class Incident:
    """Something that happened and had to be written down."""

    id: str
    client_id: str
    visit_id: str | None
    occurred_on: date
    category: IncidentCategory
    severity: IncidentSeverity
    summary: str
    action_taken: str
    reported_by: str
    created_at: datetime
    #: Open until somebody closes it, and the closing is kept with its date.
    state: IncidentState = IncidentState.OPEN
    closed_on: date | None = None
    closed_by: str | None = None


@dataclass(frozen=True, slots=True)
class IncidentAction:
    """One thing the agency said it would do about an incident."""

    id: str
    incident_id: str
    description: str
    owner: str
    due_on: date
    done_on: date | None
    done_by: str | None
    created_at: datetime
    created_by: str


@dataclass(frozen=True, slots=True)
class Medication:
    """A standing instruction to give a medicine at a time of day."""

    id: str
    client_id: str
    name: str
    dose: str
    route: MedRoute
    due_minute: int
    starts_on: date
    ends_on: date | None
    instructions: str
    status: MedStatus
    created_at: datetime
    updated_at: datetime

    def covers(self, day_on: date) -> bool:
        """Whether this prescription was in force on a day.

        The dates decide, not the status: stopping a medicine sets its end date,
        and the days before that end still had doses due. ``status`` says what
        the record looks like now, which is a different question.
        """
        if day_on < self.starts_on:
            return False
        return self.ends_on is None or day_on <= self.ends_on


@dataclass(frozen=True, slots=True)
class MedicationEvent:
    """What happened to one dose on one day."""

    id: str
    medication_id: str
    client_id: str
    visit_id: str | None
    due_on: date
    outcome: MedOutcome
    note: str
    recorded_at: datetime
    recorded_by: str


@dataclass(frozen=True, slots=True)
class VisitNote:
    """What a carer wrote about a visit, and who wrote it."""

    id: str
    visit_id: str
    note: str
    recorded_at: datetime
    recorded_by: str


@dataclass(frozen=True, slots=True)
class CarerCredential:
    """One clearance a carer holds, with the day it was issued and the day it lapses."""

    id: str
    carer_id: str
    kind: CredentialKind
    reference: str
    issued_on: date
    expires_on: date | None
    note: str
    created_at: datetime
    created_by: str


@dataclass(frozen=True, slots=True)
class Visit:
    id: str
    client_id: str
    plan_visit_id: str | None
    carer_id: str | None
    visit_date: date
    window_start_minute: int
    window_end_minute: int
    duration_minutes: int
    task: str
    required_skill: str | None
    state: VisitState
    started_at: datetime | None
    completed_at: datetime | None
    minutes_delivered: int | None
    outcome_note: str | None
    created_at: datetime
    updated_at: datetime

    @property
    def window(self) -> str:
        return f"{format_minute(self.window_start_minute)}-{format_minute(self.window_end_minute)}"


@dataclass(frozen=True, slots=True)
class CarerPattern:
    """A weekday a carer never works, and the reason a coordinator can read."""

    id: str
    carer_id: str
    weekday: int
    note: str
    created_at: datetime
    created_by: str
