"""Idle carers, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing
from rotessa.cli.render.collection import csv_text
from rotessa.domain.carer_idle import CarerIdle


def _share(value: float | None) -> str:
    """A share of the active carers, or a dash when nobody is on the books."""
    return "-" if value is None else f"{value:.0%}"


def carer_idle_text(report: CarerIdle) -> str:
    """Every active carer with nothing in the window."""
    body = listing(
        report.rows,
        "Every active carer had a visit in the window.",
        ["Carer", "Contracted hours a week"],
        lambda row: [
            row.carer_reference,
            f"{row.contracted_minutes_per_week // 60}.{row.contracted_minutes_per_week % 60:02d}",
        ],
    )
    return (
        f"{body}\n  {report.idle} of {report.carers_on_books} active carers had nothing "
        f"({_share(report.share)} of the books)"
    )


def carer_idle_csv(report: CarerIdle) -> str:
    """The same rows as a file."""
    return csv_text(
        ["carer_reference", "contracted_minutes_per_week"],
        [[row.carer_reference, str(row.contracted_minutes_per_week)] for row in report.rows],
    )
