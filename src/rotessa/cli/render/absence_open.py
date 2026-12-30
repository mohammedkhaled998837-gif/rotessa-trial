"""Carers away now, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing
from rotessa.cli.render.collection import csv_text
from rotessa.domain.absence_open import AbsenceOpen


def absence_open_text(report: AbsenceOpen) -> str:
    """Every carer away, the longest first."""
    body = listing(
        report.rows,
        "No carer is away as of that day.",
        ["Carer", "Kind", "Away since", "Days", "Back on"],
        lambda row: [
            row.carer_reference,
            row.kind,
            row.starts_on.isoformat(),
            str(row.days_away),
            "-" if row.return_to_work_on is None else row.return_to_work_on.isoformat(),
        ],
    )
    return (
        f"{body}\n  {report.carers} carers are away as of {report.as_of.isoformat()}, "
        f"{report.no_return_date} with no return date, the longest {report.longest_days} days"
    )


def absence_open_csv(report: AbsenceOpen) -> str:
    """The same rows as a file."""
    return csv_text(
        ["carer_reference", "kind", "starts_on", "days_away", "return_to_work_on"],
        [
            [
                row.carer_reference,
                row.kind,
                row.starts_on.isoformat(),
                str(row.days_away),
                "" if row.return_to_work_on is None else row.return_to_work_on.isoformat(),
            ]
            for row in report.rows
        ],
    )
