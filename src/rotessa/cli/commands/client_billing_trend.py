"""The handler for what each client was billed month by month."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import client_billing_trend as view_render
from rotessa.domain import client_billing_trend as trend_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the client billing trend report."""
    parser = common.add_window(
        actions,
        "client-billing-trend",
        "what each client was billed, month by month",
        handle_client_billing_trend,
    )
    common.add_csv(parser)


def handle_client_billing_trend(ctx: CliContext, args: argparse.Namespace) -> int:
    report = trend_rules.client_billing_trend(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "client_reference": row.client_reference,
                "month": row.month_start.isoformat()[:7],
                "minutes": row.minutes,
                "billed_cents": row.billed_cents,
            }
            for row in report.rows
        ],
        view_render.client_billing_trend_csv(report)
        if args.csv
        else view_render.client_billing_trend_text(report),
    )
    return 0
