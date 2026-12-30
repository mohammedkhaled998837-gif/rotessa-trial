"""The handler for what care the agency won in the window."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import new_business as view_render
from rotessa.domain import new_business as business_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the new business report."""
    parser = common.add_window(
        actions, "new-business", "what care the agency won in the window", handle_new_business
    )
    common.add_csv(parser)


def handle_new_business(ctx: CliContext, args: argparse.Namespace) -> int:
    report = business_rules.new_business(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "client_reference": row.client_reference,
                "client_name": row.client_name,
                "funder_reference": row.funder_reference,
                "starts_on": row.starts_on.isoformat(),
                "weekly_minutes": row.weekly_minutes,
                "weekly_value_cents": row.weekly_value_cents,
            }
            for row in report.rows
        ],
        view_render.new_business_csv(report) if args.csv else view_render.new_business_text(report),
    )
    return 0
