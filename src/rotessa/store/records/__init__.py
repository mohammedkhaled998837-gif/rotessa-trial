"""What a row looks like once it is out of the database.

Plain frozen dataclasses: the store fills them, the domain layer reasons about
them, and the CLI formats them. No code above the store touches a cursor.

They are split by what they describe, and this module is the one name every
caller imports, so a row moving between the files beside it is not a change to
anybody who reads a record.
"""

from __future__ import annotations

from rotessa.store.records._care import (
    Absence,
    CarerCredential,
    CarerPattern,
    ClientRisk,
    Complaint,
    Incident,
    IncidentAction,
    Medication,
    MedicationEvent,
    MedicineReturn,
    Supervision,
    Training,
    Visit,
    VisitNote,
)
from rotessa.store.records._money import (
    CarerRate,
    CreditNote,
    Funder,
    FunderRate,
    Instalment,
    Invoice,
    InvoiceDispute,
    InvoiceLine,
    InvoiceReminder,
    PayLine,
    Payment,
    Refund,
    WriteOff,
)
from rotessa.store.records._people import (
    CarePlan,
    Carer,
    Client,
    ClientContact,
    ClientPause,
    Peep,
    PlanVisit,
    RotaPublication,
    format_minute,
)

__all__ = [
    "Absence",
    "CarePlan",
    "Carer",
    "CarerCredential",
    "CarerPattern",
    "CarerRate",
    "Client",
    "ClientContact",
    "ClientPause",
    "ClientRisk",
    "Complaint",
    "CreditNote",
    "Funder",
    "FunderRate",
    "Incident",
    "IncidentAction",
    "Instalment",
    "Invoice",
    "InvoiceDispute",
    "InvoiceLine",
    "InvoiceReminder",
    "Medication",
    "MedicationEvent",
    "MedicineReturn",
    "PayLine",
    "Payment",
    "Peep",
    "PlanVisit",
    "Refund",
    "RotaPublication",
    "Supervision",
    "Training",
    "Visit",
    "VisitNote",
    "WriteOff",
    "format_minute",
]
