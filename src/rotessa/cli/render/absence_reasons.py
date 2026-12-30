"""Why carers are away, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing
from rotessa.cli.render.collection import csv_text
from rotessa.domain.absence_reasons import AbsenceReport


def absence_reasons_text(report: AbsenceReport) -> str:
    """Each kind of absence with the days it cost, then the reasons given."""
    kinds = listing(
        report.kinds,
        "No carer was away in the window.",
        ["Kind", "Absences", "Carers", "Days"],
        lambda row: [row.kind, str(row.absences), str(row.carers), str(row.days)],
    )
    reasons = listing(
        report.reasons,
        "",
        ["Reason", "Absences", "Days"],
        lambda row: [row.reason, str(row.absences), str(row.days)],
    )
    body = f"{kinds}\n\n{reasons}" if reasons else kinds
    return f"{body}\n  {report.days} days across {report.carers} carers"


def absence_reasons_csv(report: AbsenceReport) -> str:
    """The same rows as a file, kinds first and reasons underneath."""
    rows = [[row.kind, "kind", str(row.absences), str(row.days)] for row in report.kinds]
    rows += [[row.reason, "reason", str(row.absences), str(row.days)] for row in report.reasons]
    return csv_text(["name", "counted_as", "absences", "days"], rows)
