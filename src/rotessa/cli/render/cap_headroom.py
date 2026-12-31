"""How much of a contract's funded week is unbooked, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing, money, signed_hours
from rotessa.cli.render.collection import csv_text
from rotessa.domain.cap_headroom import CapHeadroom


def cap_headroom_text(report: CapHeadroom) -> str:
    """Each contract's funded week, what its plans ask for and the difference."""
    body = listing(
        report.rows,
        "No contracts on the books.",
        ["Contract", "Clients", "Funded", "Planned", "Headroom", "A week"],
        lambda row: [
            row.funder_reference,
            str(row.clients),
            "-"
            if row.funded_minutes_per_week is None
            else signed_hours(row.funded_minutes_per_week),
            signed_hours(row.planned_minutes_per_week),
            "-" if row.headroom_minutes is None else signed_hours(row.headroom_minutes),
            "-" if row.headroom_cents is None else money(row.headroom_cents),
        ],
    )
    return (
        f"{body}\n  {report.over_minutes} minutes a week past the caps, "
        f"{money(report.overrun_cents)} a week of care nobody can bill; "
        f"{money(report.headroom_cents)} a week still unbooked"
    )


def cap_headroom_csv(report: CapHeadroom) -> str:
    """The same rows as a file, one contract each."""
    return csv_text(
        [
            "funder_reference",
            "funder_name",
            "clients",
            "funded_minutes_per_week",
            "planned_minutes_per_week",
            "headroom_minutes",
            "headroom_cents",
        ],
        [
            [
                row.funder_reference,
                row.funder_name,
                str(row.clients),
                "" if row.funded_minutes_per_week is None else str(row.funded_minutes_per_week),
                str(row.planned_minutes_per_week),
                "" if row.headroom_minutes is None else str(row.headroom_minutes),
                "" if row.headroom_cents is None else str(row.headroom_cents),
            ]
            for row in report.rows
        ],
    )
