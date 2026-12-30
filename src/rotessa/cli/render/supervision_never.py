"""Carers nobody has supervised, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing
from rotessa.cli.render.collection import csv_text
from rotessa.domain.supervision_never import SupervisionNever


def _share(value: float | None) -> str:
    """A share of the active carers, or a dash when nobody is on the books."""
    return "-" if value is None else f"{value:.0%}"


def supervision_never_text(report: SupervisionNever) -> str:
    """Every active carer nobody has supervised."""
    body = listing(
        report.rows,
        "Every active carer has a supervision on record.",
        ["Carer"],
        lambda row: [row.carer_reference],
    )
    return (
        f"{body}\n  {report.carers} of {report.carers_on_books} active carers have no supervision "
        f"as of {report.as_of.isoformat()} ({_share(report.share)} of the books)"
    )


def supervision_never_csv(report: SupervisionNever) -> str:
    """The same rows as a file."""
    return csv_text(["carer_reference"], [[row.carer_reference] for row in report.rows])
