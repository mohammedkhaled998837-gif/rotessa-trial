"""The handler for complaints month by month."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import complaint_trend as view_render
from rotessa.domain import complaint_trend as trend_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the complaint trend report."""
    parser = common.add_window(
        actions, "complaint-trend", "complaints month by month", handle_complaint_trend
    )
    common.add_csv(parser)


def handle_complaint_trend(ctx: CliContext, args: argparse.Namespace) -> int:
    trend = trend_rules.complaint_trend(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "month": month.month_start.isoformat()[:7],
                "received": month.received,
                "closed": month.closed,
                "average_days": month.average_days,
            }
            for month in trend.months
        ],
        view_render.complaint_trend_csv(trend)
        if args.csv
        else view_render.complaint_trend_text(trend),
    )
    return 0
