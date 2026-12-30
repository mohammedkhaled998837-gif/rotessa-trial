"""The concentration of the billing, as a table and as a file."""

from __future__ import annotations

from collections.abc import Sequence

from rotessa.cli.render.base import listing, money
from rotessa.cli.render.billing import decimal_cents
from rotessa.cli.render.collection import csv_text
from rotessa.domain.concentration import Concentration, ConcentrationMonth


def _percent(basis_points: int) -> str:
    return f"{basis_points / 100:.1f}%"


def concentration_text(figure: Concentration) -> str:
    """Each funder's billing with its share, and what the top of the list comes to."""
    body = listing(
        figure.shares,
        "Nothing billed in the window.",
        ["Funder", "Billed", "Share"],
        lambda share: [
            share.funder_reference,
            money(share.billed_cents),
            _percent(share.share_bp),
        ],
    )
    summary = (
        f"  billed {money(figure.billed_cents)} across {figure.funder_count} funders\n"
        f"  top funder {_percent(figure.top_one_bp)}, "
        f"top three {_percent(figure.top_three_bp)}"
    )
    return f"{body}\n{summary}"


def concentration_csv(figure: Concentration) -> str:
    """The same rows as a file, with the share in percent to two places."""
    return csv_text(
        ["funder", "billed", "share_percent"],
        [
            [
                share.funder_reference,
                decimal_cents(share.billed_cents),
                f"{share.share_bp / 100:.2f}",
            ]
            for share in figure.shares
        ],
    )


def concentration_month_text(months: Sequence[ConcentrationMonth]) -> str:
    """The month by month trend: what was billed, how many funders, and the top share."""
    return listing(
        months,
        "Nothing billed in the window.",
        ["Month", "Billed", "Funders", "Top funder", "Top three"],
        lambda month: [
            month.month_start.isoformat()[:7],
            money(month.billed_cents),
            str(month.funder_count),
            _percent(month.top_one_bp),
            _percent(month.top_three_bp),
        ],
    )


def concentration_month_csv(months: Sequence[ConcentrationMonth]) -> str:
    """The same months as a file, one row each."""
    return csv_text(
        ["month", "billed", "funders", "top_funder_percent", "top_three_percent"],
        [
            [
                month.month_start.isoformat()[:7],
                decimal_cents(month.billed_cents),
                str(month.funder_count),
                f"{month.top_one_bp / 100:.2f}",
                f"{month.top_three_bp / 100:.2f}",
            ]
            for month in months
        ],
    )
