"""The handler for the concentration report.

It lives beside the other money views rather than in the module that registers the
report, because that module is close to the size this repository allows a file to hold
and a handler is a small thing to give a home of its own.
"""

from __future__ import annotations

import argparse

from rotessa.cli.context import CliContext
from rotessa.cli.render import concentration as view_render
from rotessa.domain import concentration as concentration_rules


def handle_concentration(ctx: CliContext, args: argparse.Namespace) -> int:
    if args.by_month:
        months = concentration_rules.concentration_by_month(
            ctx.database, start=args.start, end=args.end
        )
        ctx.emit(
            [
                {
                    "month": month.month_start.isoformat()[:7],
                    "billed_cents": month.billed_cents,
                    "funders": month.funder_count,
                    "top_one_bp": month.top_one_bp,
                    "top_three_bp": month.top_three_bp,
                }
                for month in months
            ],
            view_render.concentration_month_csv(months)
            if args.csv
            else view_render.concentration_month_text(months),
        )
        return 0
    figure = concentration_rules.concentration(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        {
            "billed_cents": figure.billed_cents,
            "funders": [
                {
                    "funder": share.funder_reference,
                    "billed_cents": share.billed_cents,
                    "share_bp": share.share_bp,
                }
                for share in figure.shares
            ],
            "top_one_bp": figure.top_one_bp,
            "top_three_bp": figure.top_three_bp,
        },
        view_render.concentration_csv(figure)
        if args.csv
        else view_render.concentration_text(figure),
    )
    return 0
