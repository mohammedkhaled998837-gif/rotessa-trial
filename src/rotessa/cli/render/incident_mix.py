"""What kinds of incident happen, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing
from rotessa.cli.render.collection import csv_text
from rotessa.domain.incident_mix import IncidentMix


def incident_mix_text(mix: IncidentMix) -> str:
    """Each category's incidents by severity, the busiest category first."""
    body = listing(
        mix.categories,
        "No incidents were recorded in the window.",
        ["Category", "Low", "Medium", "High", "Total"],
        lambda row: [
            row.category,
            str(row.low),
            str(row.medium),
            str(row.high),
            str(row.incidents),
        ],
    )
    return (
        f"{body}\n  {mix.incidents} incidents, {mix.high} of them high ({mix.high_bp / 100:.1f}%)"
    )


def incident_mix_csv(mix: IncidentMix) -> str:
    """The same rows as a file, one category each."""
    return csv_text(
        ["category", "low", "medium", "high", "total"],
        [
            [row.category, str(row.low), str(row.medium), str(row.high), str(row.incidents)]
            for row in mix.categories
        ],
    )
