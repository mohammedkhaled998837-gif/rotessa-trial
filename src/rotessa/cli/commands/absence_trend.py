"""The handler for absence month by month."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import absence_trend as view_render
from rotessa.domain import absence_trend as trend_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the absence trend report."""
    parser = common.add_window(
        actions, "absence-trend", "absence month by month", handle_absence_trend
    )
    common.add_csv(parser)


def handle_absence_trend(ctx: CliContext, args: argparse.Namespace) -> int:
    trend = trend_rules.absence_trend(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "month": month.month_start.isoformat()[:7],
                "spells": month.spells,
                "days": month.days,
                "carers": month.carers,
            }
            for month in trend.months
        ],
        view_render.absence_trend_csv(trend) if args.csv else view_render.absence_trend_text(trend),
    )
    return 0
