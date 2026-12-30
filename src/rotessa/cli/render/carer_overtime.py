"""Carers over their contract, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing
from rotessa.cli.render.collection import csv_text
from rotessa.domain.carer_overtime import CarerOvertime


def _hours(minutes: int) -> str:
    """Minutes as hours and minutes, the way a rota is read."""
    return f"{minutes // 60}.{minutes % 60:02d}"


def _share(value: float | None) -> str:
    """How far over the contract, or a dash when the contract is nothing."""
    return "-" if value is None else f"{value:.0%}"


def carer_overtime_text(report: CarerOvertime) -> str:
    """Every carer over their contract, the furthest over first."""
    body = listing(
        report.rows,
        "No carer is booked past their contract in the window.",
        ["Carer", "Booked", "Contracted", "Over", "Share"],
        lambda row: [
            row.carer_reference,
            _hours(row.booked_minutes),
            _hours(row.contracted_minutes),
            _hours(row.over_minutes),
            _share(row.over_share),
        ],
    )
    return (
        f"{body}\n  {report.carers} carers are over their contract by "
        f"{_hours(report.over_minutes)} across {report.weeks} weeks"
    )


def carer_overtime_csv(report: CarerOvertime) -> str:
    """The same rows as a file."""
    return csv_text(
        ["carer_reference", "booked_minutes", "contracted_minutes", "over_minutes"],
        [
            [
                row.carer_reference,
                str(row.booked_minutes),
                str(row.contracted_minutes),
                str(row.over_minutes),
            ]
            for row in report.rows
        ],
    )
