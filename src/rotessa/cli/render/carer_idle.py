"""Idle carers, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import signed_hours
from rotessa.cli.render.report_table import ReportTable
from rotessa.domain.carer_idle import CarerIdle


def _share(value: float | None) -> str:
    """A share of the active carers, or a dash when nobody is on the books."""
    return "-" if value is None else f"{value:.0%}"


def carer_idle_table(report: CarerIdle) -> ReportTable:
    """Every active carer with nothing in the window."""
    return ReportTable(
        fields=["carer_reference", "contracted_minutes_per_week"],
        rows=[
            (
                row.carer_reference,
                row.contracted_minutes_per_week,
            )
            for row in report.rows
        ],
        headings=["Carer", "Contracted hours a week"],
        empty="Every active carer had a visit in the window.",
        total=(
            f"{report.idle} of {report.carers_on_books} active carers had nothing "
            f"({_share(report.share)} of the books)"
        ),
        display_rows=[
            [
                row.carer_reference,
                signed_hours(row.contracted_minutes_per_week),
            ]
            for row in report.rows
        ],
    )
