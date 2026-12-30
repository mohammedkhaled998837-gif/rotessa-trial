"""Clients, carers, their plans, contacts, pauses and published weeks."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime

from rotessa.specs.enums import (
    CarerStatus,
    ClientStatus,
    EmploymentType,
    PlanState,
)


@dataclass(frozen=True, slots=True)
class Peep:
    """A client's personal emergency evacuation plan, as last reviewed."""

    id: str
    client_id: str
    exits: str
    key_access: str
    lives_alone: bool
    contact_name: str
    contact_phone: str
    mobility_needs: str
    reviewed_on: date
    created_at: datetime
    created_by: str


@dataclass(frozen=True, slots=True)
class Client:
    id: str
    reference: str
    name: str
    funder_id: str
    address_line1: str | None
    city: str | None
    postcode: str | None
    telephone: str | None
    risk_flags: str
    status: ClientStatus
    created_at: datetime
    updated_at: datetime
    #: How a carer gets in, in the family's own words, and what is inside.
    access_notes: str = ""
    pets: str = ""


@dataclass(frozen=True, slots=True)
class CarePlan:
    id: str
    client_id: str
    version: int
    state: PlanState
    starts_on: date
    ends_on: date | None
    review_due_on: date | None
    created_at: datetime
    created_by: str


@dataclass(frozen=True, slots=True)
class PlanVisit:
    id: str
    care_plan_id: str
    weekday: int
    window_start_minute: int
    window_end_minute: int
    duration_minutes: int
    required_skill: str | None
    task: str


@dataclass(frozen=True, slots=True)
class Carer:
    id: str
    reference: str
    name: str
    employment_type: EmploymentType
    contracted_minutes_per_week: int
    pay_rate_cents: int
    status: CarerStatus
    created_at: datetime
    updated_at: datetime


@dataclass(frozen=True, slots=True)
class ClientContact:
    """Someone to ring about a client, and whether they are the emergency one."""

    id: str
    client_id: str
    name: str
    relationship: str
    telephone: str
    is_emergency: bool
    note: str
    created_at: datetime
    created_by: str


@dataclass(frozen=True, slots=True)
class ClientPause:
    """A stretch of days when a client's care is suspended, and why."""

    id: str
    client_id: str
    starts_on: date
    ends_on: date
    reason: str
    created_at: datetime
    created_by: str


@dataclass(frozen=True, slots=True)
class RotaPublication:
    """The record that one week of rota was handed to the carers."""

    id: str
    week_start: date
    note: str
    published_at: datetime
    published_by: str


def format_minute(minute: int) -> str:
    """Render a minute-from-midnight as HH:MM, refusing impossible values."""
    if not 0 <= minute <= 1439:
        raise ValueError(f"minute {minute} is outside a day")
    return f"{minute // 60:02d}:{minute % 60:02d}"
