"""The line under a report that values care nobody may be paying for."""

from __future__ import annotations

from rotessa.cli.render.base import signed_hours


def unpaid_care_line(minutes: int, valued: str = "All delivered care") -> str:
    """Say what the value covers, and how much of it no funder pays."""
    paid = (
        "no hours are above the funded hours on the bills"
        if minutes == 0
        else f"{signed_hours(minutes)} hours are above the funded hours on the bills, "
        "and nobody pays for them"
    )
    return f"  {valued} is valued at the contract rate: {paid}"
