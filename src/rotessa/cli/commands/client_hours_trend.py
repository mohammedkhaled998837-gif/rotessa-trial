"""The handler for how much care each client had by month."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import client_hours_trend as view_render
from rotessa.domain import client_hours_trend as trend_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the client hours trend report."""
    parser = common.add_window(
        actions,
        "client-hours-trend",
        "how much care each client had, month by month",
        handle_client_hours_trend,
    )
    common.add_csv(parser)


def handle_client_hours_trend(ctx: CliContext, args: argparse.Namespace) -> int:
    report = trend_rules.client_hours_trend(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "client_reference": row.client_reference,
                "month": row.month_start.isoformat()[:7],
                "delivered_minutes": row.delivered_minutes,
            }
            for row in report.rows
        ],
        view_render.client_hours_trend_csv(report)
        if args.csv
        else view_render.client_hours_trend_text(report),
    )
    return 0
