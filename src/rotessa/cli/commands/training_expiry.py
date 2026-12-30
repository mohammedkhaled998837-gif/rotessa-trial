"""The handler for which carer courses run out by month."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import training_expiry as view_render
from rotessa.domain import training_expiry as expiry_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the training expiry report."""
    parser = common.add_window(
        actions,
        "training-expiry",
        "which carer courses run out in each month, and how many carers that leaves short",
        handle_training_expiry,
    )
    common.add_csv(parser)


def handle_training_expiry(ctx: CliContext, args: argparse.Namespace) -> int:
    report = expiry_rules.training_expiry(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "month": month.month_start.isoformat()[:7],
                "courses": month.courses,
                "carers": month.carers,
                "kinds": [{"course": course, "courses": count} for course, count in month.kinds],
            }
            for month in report.months
        ],
        view_render.training_expiry_csv(report)
        if args.csv
        else view_render.training_expiry_text(report),
    )
    return 0
