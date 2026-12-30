"""What each contract pays an hour, against what an hour costs, as a table and a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing, money
from rotessa.cli.render.billing import decimal_cents
from rotessa.cli.render.collection import csv_text
from rotessa.domain.rate_gap import RateGap


def rate_gap_text(gap: RateGap) -> str:
    """The contracts, worst gap first, with the agency's own cost of an hour underneath."""
    body = listing(
        gap.funders,
        "No care was delivered in the window.",
        ["Funder", "Rate", "Cost", "Gap", "Minutes"],
        lambda funder: [
            funder.funder_reference,
            money(funder.hourly_rate_cents),
            money(funder.cost_per_hour_cents),
            money(funder.gap_cents),
            str(funder.minutes_delivered),
        ],
    )
    thin = gap.thin_contracts
    summary = (
        f"  an hour of care costs {money(gap.cost_per_hour_cents)}; "
        f"{len(thin)} of {len(gap.funders)} contracts pay less than that"
    )
    return f"{body}\n{summary}"


def rate_gap_csv(gap: RateGap) -> str:
    """The same rows as a file, one contract each."""
    return csv_text(
        ["funder", "rate", "cost", "gap", "minutes"],
        [
            [
                funder.funder_reference,
                decimal_cents(funder.hourly_rate_cents),
                decimal_cents(funder.cost_per_hour_cents),
                decimal_cents(funder.gap_cents),
                str(funder.minutes_delivered),
            ]
            for funder in gap.funders
        ],
    )
