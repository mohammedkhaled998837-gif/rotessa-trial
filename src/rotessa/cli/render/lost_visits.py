"""The care that did not happen, as a table and as a file."""

from __future__ import annotations

from collections.abc import Sequence

from rotessa.cli.render.base import listing, money
from rotessa.cli.render.collection import csv_text
from rotessa.domain.lost_visits import LostVisit, LostVisitReport


def lost_visits_text(report: LostVisitReport) -> str:
    """Each client's missed and cancelled care, the largest loss first."""
    body = listing(
        report.clients,
        "No visit was missed or cancelled in the window.",
        ["Client", "Name", "Missed", "Cancelled", "Minutes", "Value"],
        lambda row: [
            row.client_reference,
            row.client_name,
            str(row.missed_visits),
            str(row.cancelled_visits),
            str(row.missed_minutes + row.cancelled_minutes),
            money(row.value_cents),
        ],
    )
    return (
        f"{body}\n  {report.missed_minutes} minutes missed, "
        f"{report.cancelled_minutes} cancelled, {money(report.value_cents)} of missed care"
    )


def lost_visits_csv(rows: Sequence[LostVisit]) -> str:
    """The same rows as a file, one client each."""
    return csv_text(
        [
            "client",
            "name",
            "missed_visits",
            "missed_minutes",
            "cancelled_visits",
            "cancelled_minutes",
            "value_cents",
        ],
        [
            [
                row.client_reference,
                row.client_name,
                str(row.missed_visits),
                str(row.missed_minutes),
                str(row.cancelled_visits),
                str(row.cancelled_minutes),
                str(row.value_cents),
            ]
            for row in rows
        ],
    )
