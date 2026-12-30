"""The handler for what an hour of each client's care leaves."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import client_hour_margin as view_render
from rotessa.domain import client_hour_margin as hour_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the client hour margin report."""
    parser = common.add_window(
        actions,
        "client-hour-margin",
        "what an hour of each client's care leaves after the pay",
        handle_client_hour_margin,
    )
    common.add_csv(parser)


def handle_client_hour_margin(ctx: CliContext, args: argparse.Namespace) -> int:
    report = hour_rules.client_hour_margin(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "client_reference": row.client_reference,
                "client_name": row.client_name,
                "delivered_minutes": row.delivered_minutes,
                "billed_cents": row.billed_cents,
                "pay_cents": row.pay_cents,
                "margin_cents": row.margin_cents,
                "margin_per_hour_cents": row.margin_per_hour_cents,
            }
            for row in report.rows
        ],
        view_render.client_hour_margin_csv(report)
        if args.csv
        else view_render.client_hour_margin_text(report),
    )
    return 0
