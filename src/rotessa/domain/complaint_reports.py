"""Reading complaints back: what is open and how late it is.

The complaint record is written in `complaints.py`; the questions asked of it -
which are open, which are late against their own timescales, what came in over a
period - live here, so the record and its reports can be read separately.
"""

from __future__ import annotations

from datetime import date, timedelta

from rotessa.domain.complaints import ACKNOWLEDGE_DAYS, RESPOND_DAYS, ComplaintAge
from rotessa.errors import InputError
from rotessa.store import complaints as complaint_store
from rotessa.store.database import Database
from rotessa.store.records import Complaint


def open_complaints(database: Database, *, as_of: date) -> list[ComplaintAge]:
    """Every complaint not yet closed, with what is late about it."""
    rows: list[ComplaintAge] = []
    for complaint in complaint_store.open_complaints(database):
        days_held = (as_of - complaint.received_on).days
        rows.append(
            ComplaintAge(
                complaint=complaint,
                days_held=days_held,
                acknowledge_overdue=(
                    complaint.acknowledged_on is None and days_held > ACKNOWLEDGE_DAYS
                ),
                respond_overdue=complaint.responded_on is None and days_held > RESPOND_DAYS,
            )
        )
    rows.sort(key=lambda row: (-row.days_held, row.complaint.reference))
    return rows


def for_period(database: Database, *, start: date, end: date) -> list[Complaint]:
    """Complaints received in a window, oldest first."""
    if end < start:
        raise InputError(
            "the period ends before it starts",
            context={"start": start.isoformat(), "end": end.isoformat()},
        )
    return complaint_store.between(database, start=start, end=end)


def timescales() -> tuple[int, int]:
    """The acknowledgement and response timescales, in days."""
    return ACKNOWLEDGE_DAYS, RESPOND_DAYS


def respond_by(complaint: Complaint) -> date:
    """The day the answer is due."""
    return complaint.received_on + timedelta(days=RESPOND_DAYS)
