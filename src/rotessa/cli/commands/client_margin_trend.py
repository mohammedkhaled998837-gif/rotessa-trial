"""The handler for what each client made, month by month."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import client_margin_trend as view_render
from rotessa.domain import client_margin_trend as trend_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the client margin trend report."""
    parser = common.add_window(
        actions, "client-margin-trend", "what each client made, month by month", handle_margin
    )
    common.add_csv(parser)


def handle_margin(ctx: CliContext, args: argparse.Namespace) -> int:
    trend = trend_rules.client_margin_trend(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "month": row.month_start.isoformat()[:7],
                "client": row.client_reference,
                "billed_cents": row.billed_cents,
                "pay_cents": row.pay_cents,
                "margin_cents": row.margin_cents,
            }
            for row in trend.rows
        ],
        view_render.client_margin_trend_csv(trend)
        if args.csv
        else view_render.client_margin_trend_text(trend),
    )
    return 0
