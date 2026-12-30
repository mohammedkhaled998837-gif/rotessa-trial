"""The handler for what an hour of each contract's care leaves."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import funder_hour_margin as view_render
from rotessa.domain import funder_hour_margin as hour_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the funder hour margin report."""
    parser = common.add_window(
        actions,
        "funder-hour-margin",
        "what an hour of each contract's care leaves after the pay",
        handle_funder_hour_margin,
    )
    common.add_csv(parser)


def handle_funder_hour_margin(ctx: CliContext, args: argparse.Namespace) -> int:
    report = hour_rules.funder_hour_margin(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "funder_reference": row.funder_reference,
                "delivered_minutes": row.delivered_minutes,
                "billed_cents": row.billed_cents,
                "pay_cents": row.pay_cents,
                "margin_cents": row.margin_cents,
                "billed_per_hour_cents": row.billed_per_hour_cents,
                "paid_per_hour_cents": row.paid_per_hour_cents,
                "margin_per_hour_cents": row.margin_per_hour_cents,
            }
            for row in report.rows
        ],
        view_render.funder_hour_margin_csv(report)
        if args.csv
        else view_render.funder_hour_margin_text(report),
    )
    return 0
