"""The handler for what each client was billed an hour by month."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import client_rate_trend as view_render
from rotessa.domain import client_rate_trend as trend_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the client rate trend report."""
    parser = common.add_window(
        actions,
        "client-rate-trend",
        "what each client was billed an hour, month by month",
        handle_client_rate_trend,
    )
    common.add_csv(parser)


def handle_client_rate_trend(ctx: CliContext, args: argparse.Namespace) -> int:
    report = trend_rules.client_rate_trend(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "client_reference": row.client_reference,
                "month": row.month_start.isoformat()[:7],
                "minutes": row.minutes,
                "billed_cents": row.billed_cents,
                "rate_cents": row.rate_cents,
            }
            for row in report.rows
        ],
        view_render.client_rate_trend_csv(report)
        if args.csv
        else view_render.client_rate_trend_text(report),
    )
    return 0
