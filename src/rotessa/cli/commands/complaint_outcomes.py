"""The handler for how the complaints a period took in ended."""

from __future__ import annotations

import argparse

from rotessa.cli.context import CliContext
from rotessa.cli.render import complaint_outcomes as view_render
from rotessa.domain import complaint_outcomes as outcome_rules


def handle_complaint_outcomes(ctx: CliContext, args: argparse.Namespace) -> int:
    summary = outcome_rules.complaint_outcomes(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        {
            "received": summary.received,
            "closed": summary.closed,
            "open": summary.open,
            "closed_bp": summary.closed_bp,
            "average_days_to_close": summary.average_days_to_close,
            "outcomes": [
                {
                    "outcome": row.outcome,
                    "complaints": row.complaints,
                    "average_days_to_close": row.average_days,
                }
                for row in summary.outcomes
            ],
        },
        view_render.complaint_outcomes_csv(summary)
        if args.csv
        else view_render.complaint_outcomes_text(summary),
    )
    return 0
