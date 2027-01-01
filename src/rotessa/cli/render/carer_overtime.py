"""Carers over their contract, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import signed_hours
from rotessa.cli.render.report_table import ReportTable
from rotessa.domain.carer_overtime import CarerOvertime


def _share(value: float | None) -> str:
    """How far over the contract, or a dash when the contract is nothing."""
    return "-" if value is None else f"{value:.0%}"


def carer_overtime_table(report: CarerOvertime) -> ReportTable:
    """Every carer over their contract, the furthest over first."""
    return ReportTable(
        fields=["carer_reference", "booked_minutes", "contracted_minutes", "over_minutes"],
        rows=[
            (
                row.carer_reference,
                row.booked_minutes,
                row.contracted_minutes,
                row.over_minutes,
            )
            for row in report.rows
        ],
        headings=["Carer", "Booked", "Contracted", "Over", "Share"],
        empty="No carer is booked past their contract in the window.",
        total=(
            f"{report.carers} carers are over their contract by "
            f"{signed_hours(report.over_minutes)} across {report.weeks} weeks"
        ),
        display_rows=[
            [
                row.carer_reference,
                signed_hours(row.booked_minutes),
                signed_hours(row.contracted_minutes),
                signed_hours(row.over_minutes),
                _share(row.over_share),
            ]
            for row in report.rows
        ],
    )
