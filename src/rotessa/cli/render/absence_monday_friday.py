"""Absences that bracket the weekend, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing
from rotessa.cli.render.collection import csv_text
from rotessa.domain.absence_monday_friday import AbsenceMondayFriday


def absence_monday_friday_text(report: AbsenceMondayFriday) -> str:
    """The earliest first."""
    body = listing(
        report.rows,
        "No absence starts the week or ends it.",
        ["Carer", "Kind", "From", "To", "Shape"],
        lambda row: [
            row.carer_reference,
            row.kind,
            row.starts_on.isoformat(),
            "" if row.ends_on is None else row.ends_on.isoformat(),
            "Monday to Friday"
            if row.starts_week and row.ends_week
            else ("starts Monday" if row.starts_week else "ends Friday"),
        ],
    )
    return (
        f"{body}\n  {report.bracketed} of {report.absences} absences bracket a weekend "
        f"({report.share}%), {report.both} of them from Monday to Friday"
    )


def absence_monday_friday_csv(report: AbsenceMondayFriday) -> str:
    """The same rows as a file."""
    return csv_text(
        ["carer_reference", "kind", "starts_on", "ends_on", "starts_week", "ends_week"],
        [
            [
                row.carer_reference,
                row.kind,
                row.starts_on.isoformat(),
                "" if row.ends_on is None else row.ends_on.isoformat(),
                "yes" if row.starts_week else "no",
                "yes" if row.ends_week else "no",
            ]
            for row in report.rows
        ],
    )
