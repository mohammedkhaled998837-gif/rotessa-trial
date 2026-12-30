"""The handler for what was given up on by month."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import write_off_trend as view_render
from rotessa.domain import write_off_trend as trend_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the write-off trend report."""
    parser = common.add_window(
        actions, "write-off-trend", "what was given up on, month by month", handle_write_off_trend
    )
    common.add_csv(parser)


def handle_write_off_trend(ctx: CliContext, args: argparse.Namespace) -> int:
    report = trend_rules.write_off_trend(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "month": row.month_start.isoformat()[:7],
                "balances": row.balances,
                "amount_cents": row.amount_cents,
            }
            for row in report.rows
        ],
        view_render.write_off_trend_csv(report)
        if args.csv
        else view_render.write_off_trend_text(report),
    )
    return 0
