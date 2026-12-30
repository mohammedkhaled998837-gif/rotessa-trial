"""Refuge plans with no way out, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing
from rotessa.cli.render.collection import csv_text
from rotessa.domain.peep_no_exits import PeepNoExits


def peep_no_exits_text(report: PeepNoExits) -> str:
    """The plans, by client reference."""
    body = listing(
        report.rows,
        "Every refuge plan says how to get out.",
        ["Client", "Name", "Reviewed", "Lives alone", "Key access"],
        lambda row: [
            row.client_reference,
            row.client_name,
            row.reviewed_on.isoformat(),
            "yes" if row.lives_alone else "no",
            "recorded" if row.has_key_access else "missing",
        ],
    )
    return (
        f"{body}\n  {report.without_exits} of {report.plans} refuge plans do not say how to get "
        "out of the building"
    )


def peep_no_exits_csv(report: PeepNoExits) -> str:
    """The same rows as a file."""
    return csv_text(
        ["client_reference", "client_name", "reviewed_on", "lives_alone", "has_key_access"],
        [
            [
                row.client_reference,
                row.client_name,
                row.reviewed_on.isoformat(),
                "yes" if row.lives_alone else "no",
                "yes" if row.has_key_access else "no",
            ]
            for row in report.rows
        ],
    )
