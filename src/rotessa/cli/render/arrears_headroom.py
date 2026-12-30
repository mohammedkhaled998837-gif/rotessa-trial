"""How close each contract is to its arrears limit, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing, money
from rotessa.cli.render.collection import csv_text
from rotessa.domain.arrears_headroom import ArrearsHeadroom


def arrears_headroom_text(report: ArrearsHeadroom) -> str:
    """Each contract's limit, what is overdue against it and the room that is left."""
    body = listing(
        report.rows,
        "No contracts on the books.",
        ["Contract", "Limit", "Overdue", "Room", "State"],
        lambda row: [
            row.funder_reference,
            "-" if row.headroom_cents is None else money(row.arrears_limit_cents),
            money(row.overdue_cents),
            "-" if row.headroom_cents is None else money(row.headroom_cents),
            "no limit" if row.headroom_cents is None else ("at the limit" if row.at_limit else ""),
        ],
    )
    return (
        f"{body}\n  {len(report.blocked)} contracts would refuse a new invoice today, "
        f"{money(report.overdue_cents)} overdue across the book"
    )


def arrears_headroom_csv(report: ArrearsHeadroom) -> str:
    """The same rows as a file, one contract each."""
    return csv_text(
        [
            "funder_reference",
            "funder_name",
            "arrears_limit_cents",
            "overdue_cents",
            "headroom_cents",
            "at_limit",
        ],
        [
            [
                row.funder_reference,
                row.funder_name,
                str(row.arrears_limit_cents),
                str(row.overdue_cents),
                "" if row.headroom_cents is None else str(row.headroom_cents),
                "yes" if row.at_limit else "no",
            ]
            for row in report.rows
        ],
    )
