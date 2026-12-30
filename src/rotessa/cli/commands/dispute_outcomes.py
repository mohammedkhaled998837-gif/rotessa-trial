"""The handler for the disputes a period settled."""

from __future__ import annotations

import argparse

from rotessa.cli.context import CliContext
from rotessa.cli.render import dispute_outcomes as view_render
from rotessa.domain import dispute_outcomes as outcome_rules


def handle_dispute_outcomes(ctx: CliContext, args: argparse.Namespace) -> int:
    rows = outcome_rules.settled(
        ctx.database, start=args.start, end=args.end, funder_reference=args.funder
    )
    if args.by_funder:
        funders = outcome_rules.by_funder(rows)
        argued = sum(row.accepted_cents + row.rejected_cents for row in funders)
        ctx.emit(
            [
                {
                    "funder": row.funder_reference,
                    "conceded_cents": row.accepted_cents,
                    "held_cents": row.rejected_cents,
                    "settled": row.settled_count,
                    "average_days_open": row.average_days_open,
                }
                for row in funders
            ],
            view_render.by_funder_csv(funders)
            if args.csv
            else view_render.by_funder_text(funders, argued),
        )
        return 0
    outcome = outcome_rules.summarise(rows)
    ctx.emit(
        {
            "settled": outcome.settled_count,
            "conceded_cents": outcome.accepted_cents,
            "held_cents": outcome.rejected_cents,
            "conceded_bp": outcome.conceded_bp,
            "average_days_open": outcome.average_days_open,
            "disputes": [
                {
                    "invoice": row.invoice_number,
                    "funder": row.funder_reference,
                    "amount_cents": row.amount_cents,
                    "opened_on": row.opened_on.isoformat(),
                    "resolved_on": row.resolved_on.isoformat(),
                    "days_open": row.days_open,
                    "outcome": row.outcome,
                }
                for row in rows
            ],
        },
        view_render.settled_csv(rows) if args.csv else view_render.settled_text(rows, outcome),
    )
    return 0
