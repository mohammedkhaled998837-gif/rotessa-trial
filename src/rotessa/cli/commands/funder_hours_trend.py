"""The handler for how much of the rota each contract carried by month."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import funder_hours_trend as view_render
from rotessa.domain import funder_hours_trend as trend_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the funder hours trend report."""
    parser = common.add_window(
        actions,
        "funder-hours-trend",
        "how much of the rota each contract carried, month by month",
        handle_funder_hours_trend,
    )
    common.add_csv(parser)


def handle_funder_hours_trend(ctx: CliContext, args: argparse.Namespace) -> int:
    report = trend_rules.funder_hours_trend(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "funder_reference": row.funder_reference,
                "month": row.month_start.isoformat()[:7],
                "delivered_minutes": row.delivered_minutes,
            }
            for row in report.rows
        ],
        view_render.funder_hours_trend_csv(report)
        if args.csv
        else view_render.funder_hours_trend_text(report),
    )
    return 0
