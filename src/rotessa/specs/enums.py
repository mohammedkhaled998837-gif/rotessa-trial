"""Closed sets of values the tool understands.

Each is a ``str`` enum so it can be stored and printed directly, and each has
a parser that refuses an unknown value with a typed error rather than letting
it reach the database as free text.
"""

from __future__ import annotations

from enum import Enum
from typing import TypeVar

from rotessa.errors import InputError

_EnumT = TypeVar("_EnumT", bound=Enum)


class _Labelled(str, Enum):
    """A string enum that knows how to parse itself."""

    @classmethod
    def parse(cls: type[_EnumT], text: str, *, field: str) -> _EnumT:
        raw = text.strip().lower().replace("-", "_")
        for member in cls:
            if str(member.value) == raw:
                return member
        options = ", ".join(sorted(str(member.value) for member in cls))
        raise InputError(
            f"{field} is not one of: {options}",
            context={"field": field, "value": text},
        )

    def __str__(self) -> str:
        return str(self.value)


class ClientStatus(_Labelled):
    ACTIVE = "active"
    SUSPENDED = "suspended"
    CLOSED = "closed"


class PlanState(_Labelled):
    ACTIVE = "active"
    SUPERSEDED = "superseded"
    ENDED = "ended"


class EmploymentType(_Labelled):
    EMPLOYED = "employed"
    BANK = "bank"


class CarerStatus(_Labelled):
    ACTIVE = "active"
    INACTIVE = "inactive"


class VisitState(_Labelled):
    PLANNED = "planned"
    ASSIGNED = "assigned"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    MISSED = "missed"
    CANCELLED = "cancelled"


class ReminderChannel(_Labelled):
    EMAIL = "email"
    POST = "post"
    PHONE = "phone"


class RiskKind(_Labelled):
    FALLS = "falls"
    MOVING_AND_HANDLING = "moving_and_handling"
    PRESSURE_CARE = "pressure_care"
    NUTRITION = "nutrition"
    MEDICATION = "medication"
    BEHAVIOUR = "behaviour"
    ENVIRONMENTAL = "environmental"
    OTHER = "other"


class RiskLevel(_Labelled):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class SupervisionKind(_Labelled):
    ONE_TO_ONE = "one_to_one"
    APPRAISAL = "appraisal"
    PROBATION = "probation"
    SPOT_CHECK = "spot_check"


class ReturnMethod(_Labelled):
    PHARMACY = "pharmacy"
    FAMILY = "family"
    DISPOSAL = "disposal"


class AbsenceKind(_Labelled):
    SICKNESS = "sickness"
    INJURY = "injury"
    COMPASSIONATE = "compassionate"
    UNPAID = "unpaid"
    OTHER = "other"


class TrainingCourse(_Labelled):
    SAFEGUARDING = "safeguarding"
    MOVING_AND_HANDLING = "moving_and_handling"
    MEDICATION = "medication"
    FIRST_AID = "first_aid"
    INFECTION_CONTROL = "infection_control"
    FOOD_HYGIENE = "food_hygiene"


class CredentialKind(_Labelled):
    DBS = "dbs"
    RIGHT_TO_WORK = "right_to_work"
    FIRST_AID = "first_aid"
    MEDICATION = "medication"
    MANUAL_HANDLING = "manual_handling"
    SAFEGUARDING = "safeguarding"
    FOOD_HYGIENE = "food_hygiene"
    DRIVING_LICENCE = "driving_licence"
    OTHER = "other"


class IncidentCategory(_Labelled):
    FALL = "fall"
    MEDICATION = "medication"
    SAFEGUARDING = "safeguarding"
    INJURY = "injury"
    OTHER = "other"


class IncidentSeverity(_Labelled):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class ComplaintState(_Labelled):
    OPEN = "open"
    ACKNOWLEDGED = "acknowledged"
    ANSWERED = "answered"
    CLOSED = "closed"


class IncidentState(_Labelled):
    OPEN = "open"
    CLOSED = "closed"


class MedRoute(_Labelled):
    ORAL = "oral"
    TOPICAL = "topical"
    INHALED = "inhaled"
    INJECTION = "injection"
    OTHER = "other"


class MedOutcome(_Labelled):
    GIVEN = "given"
    REFUSED = "refused"
    WITHHELD = "withheld"
    UNAVAILABLE = "unavailable"


class MedStatus(_Labelled):
    ACTIVE = "active"
    STOPPED = "stopped"


class InvoiceState(_Labelled):
    DRAFT = "draft"
    ISSUED = "issued"
    PART_PAID = "part_paid"
    PAID = "paid"
    #: Nothing is owed because the agency decided not to collect the rest. Not
    #: the same as paid: nobody paid, and not void: the claim stood.
    WRITTEN_OFF = "written_off"
    VOID = "void"


class PaymentMethod(_Labelled):
    BANK_TRANSFER = "bank_transfer"
    CARD = "card"
    CASH = "cash"
    CHEQUE = "cheque"


class FunderStatus(_Labelled):
    ACTIVE = "active"
    CLOSED = "closed"
