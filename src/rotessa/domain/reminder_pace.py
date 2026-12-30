"""How hard the agency chased its unpaid invoices each month, and by which route.

The reminder list shows what went out and the aged debt report shows what is still owed. Neither
shows the pace: a month that sent forty emails about nine invoices is a month of pressure, and a
month that sent nine letters about forty invoices is a month of waiting. Both read as one count.

A reminder is read against the month it was sent in, the invoice count is the distinct invoices
chased, and the route split says whether the agency was writing or calling.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date

from rotessa.errors import InputError
from rotessa.specs.enums import ReminderChannel
from rotessa.store import reminders as reminder_store
from rotessa.store.database import Database
from rotessa.store.records import InvoiceReminder


@dataclass(frozen=True, slots=True)
class ReminderMonth:
    """One month of chasing."""

    month_start: date
    reminders: int
    invoices: int
    channels: tuple[tuple[str, int], ...]

    @property
    def per_invoice(self) -> float | None:
        """How many reminders an invoice took, on average."""
        if self.invoices == 0:
            return None
        return self.reminders / self.invoices

    @property
    def busiest(self) -> str | None:
        """The route most of the month's reminders went by."""
        if not self.channels:
            return None
        return sorted(self.channels, key=lambda pair: (-pair[1], pair[0]))[0][0]


@dataclass(frozen=True, slots=True)
class ReminderPace:
    """The months of the window."""

    months: tuple[ReminderMonth, ...]

    @property
    def reminders(self) -> int:
        return sum(month.reminders for month in self.months)


def _month_start(day: date) -> date:
    return day.replace(day=1)


def _span(start: date, end: date) -> tuple[date, ...]:
    months: list[date] = []
    cursor = _month_start(start)
    while cursor <= end:
        months.append(cursor)
        cursor = (
            date(cursor.year + 1, 1, 1)
            if cursor.month == 12
            else date(cursor.year, cursor.month + 1, 1)
        )
    return tuple(months)


def reminder_pace(database: Database, *, start: date, end: date) -> ReminderPace:
    """How many reminders each month sent, about how many invoices and by which route."""
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    records: Sequence[InvoiceReminder] = reminder_store.between(database, start=start, end=end)

    months: list[ReminderMonth] = []
    for month in _span(start, end):
        sent = [record for record in records if _month_start(record.sent_on) == month]
        counts: dict[ReminderChannel, int] = {}
        for record in sent:
            counts[record.channel] = counts.get(record.channel, 0) + 1
        months.append(
            ReminderMonth(
                month_start=month,
                reminders=len(sent),
                invoices=len({record.invoice_id for record in sent}),
                channels=tuple(
                    sorted(
                        ((str(channel), count) for channel, count in counts.items()),
                        key=lambda pair: (-pair[1], pair[0]),
                    )
                ),
            )
        )
    return ReminderPace(months=tuple(months))
