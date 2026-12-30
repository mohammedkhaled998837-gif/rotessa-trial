"""The handler for what should have arrived against what did."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import cash_variance as view_render
from rotessa.domain import cash_variance as variance_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the cash variance report."""
    parser = common.add_window(
        actions, "cash-variance", "what arrived against what was still owed", handle_cash_variance
    )
    common.add_csv(parser)


def handle_cash_variance(ctx: CliContext, args: argparse.Namespace) -> int:
    report = variance_rules.cash_variance(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "month": month.month_start.isoformat()[:7],
                "still_due_cents": month.still_due_cents,
                "received_cents": month.received_cents,
                "gap_cents": month.gap_cents,
                "gap_bp": month.gap_bp,
            }
            for month in report.months
        ],
        view_render.cash_variance_csv(report)
        if args.csv
        else view_render.cash_variance_text(report),
    )
    return 0
