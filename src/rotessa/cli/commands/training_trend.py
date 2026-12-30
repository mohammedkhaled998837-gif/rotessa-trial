"""The handler for how much training was completed by month."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import training_trend as view_render
from rotessa.domain import training_trend as trend_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the training trend report."""
    parser = common.add_window(
        actions,
        "training-trend",
        "how much training was completed, month by month",
        handle_training_trend,
    )
    common.add_csv(parser)


def handle_training_trend(ctx: CliContext, args: argparse.Namespace) -> int:
    report = trend_rules.training_trend(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "month": row.month_start.isoformat()[:7],
                "certificates": row.certificates,
                "carers": row.carers,
                "courses": row.courses,
            }
            for row in report.rows
        ],
        view_render.training_trend_csv(report)
        if args.csv
        else view_render.training_trend_text(report),
    )
    return 0
