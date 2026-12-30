"""The handler for what each contract pays an hour against what an hour costs."""

from __future__ import annotations

import argparse

from rotessa.cli.context import CliContext
from rotessa.cli.render import rate_gap as view_render
from rotessa.domain import rate_gap as rate_gap_rules


def handle_rate_gap(ctx: CliContext, args: argparse.Namespace) -> int:
    gap = rate_gap_rules.rate_gap(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        {
            "cost_per_hour_cents": gap.cost_per_hour_cents,
            "funders": [
                {
                    "funder": funder.funder_reference,
                    "rate_cents": funder.hourly_rate_cents,
                    "cost_per_hour_cents": funder.cost_per_hour_cents,
                    "gap_cents": funder.gap_cents,
                    "minutes_delivered": funder.minutes_delivered,
                }
                for funder in gap.funders
            ],
        },
        view_render.rate_gap_csv(gap) if args.csv else view_render.rate_gap_text(gap),
    )
    return 0
