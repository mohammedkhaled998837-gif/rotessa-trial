"""The handler for how often medicine was refused by month."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import refusal_trend as view_render
from rotessa.domain import refusal_trend as trend_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the refusal trend report."""
    parser = common.add_window(
        actions,
        "refusal-trend",
        "how often medicine was refused, month by month",
        handle_refusal_trend,
    )
    common.add_csv(parser)


def handle_refusal_trend(ctx: CliContext, args: argparse.Namespace) -> int:
    report = trend_rules.refusal_trend(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "month": row.month_start.isoformat()[:7],
                "doses": row.doses,
                "refused": row.refused,
                "withheld": row.withheld,
                "refused_bp": row.refused_bp,
            }
            for row in report.rows
        ],
        view_render.refusal_trend_csv(report)
        if args.csv
        else view_render.refusal_trend_text(report),
    )
    return 0
