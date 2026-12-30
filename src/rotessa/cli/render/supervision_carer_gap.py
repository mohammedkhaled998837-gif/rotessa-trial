"""Supervision waits by carer, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing
from rotessa.cli.render.collection import csv_text
from rotessa.domain.supervision_carer_gap import SupervisionCarerGap


def _mean(value: float | None) -> str:
    """An average wait in days, or a dash when there was no gap."""
    return "-" if value is None else f"{value:.1f}"


def supervision_carer_gap_text(report: SupervisionCarerGap) -> str:
    """Every carer seen in the window, the longest average wait first."""
    body = listing(
        report.rows,
        "No supervision was held in the window.",
        ["Carer", "Held", "Gaps", "Average wait", "Longest wait"],
        lambda row: [
            row.carer_reference,
            str(row.held),
            str(row.gaps),
            _mean(row.mean_gap),
            f"{row.longest_gap}d",
        ],
    )
    return f"{body}\n  {report.carers} carers seen, the longest wait {report.longest_gap} days"


def supervision_carer_gap_csv(report: SupervisionCarerGap) -> str:
    """The same rows as a file."""
    return csv_text(
        ["carer_reference", "held", "gaps", "mean_gap_days", "longest_gap_days"],
        [
            [
                row.carer_reference,
                str(row.held),
                str(row.gaps),
                "" if row.mean_gap is None else f"{row.mean_gap:.1f}",
                str(row.longest_gap),
            ]
            for row in report.rows
        ],
    )
