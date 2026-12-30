"""The handler for the hours delivered against the hours billed."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import billing_hours as view_render
from rotessa.domain import billing_hours as hours_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the billing hours report."""
    parser = common.add_window(
        actions,
        "billing-hours",
        "the hours delivered against the hours billed",
        handle_billing_hours,
    )
    common.add_csv(parser)


def handle_billing_hours(ctx: CliContext, args: argparse.Namespace) -> int:
    report = hours_rules.billing_hours(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "month": month.month_start.isoformat()[:7],
                "delivered_minutes": month.delivered_minutes,
                "billed_minutes": month.billed_minutes,
                "gap_minutes": month.gap_minutes,
                "gap_bp": month.gap_bp,
            }
            for month in report.months
        ],
        view_render.billing_hours_csv(report)
        if args.csv
        else view_render.billing_hours_text(report),
    )
    return 0
