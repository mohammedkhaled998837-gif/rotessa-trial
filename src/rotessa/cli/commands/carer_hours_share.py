"""The handler for how much of the delivered care each carer did."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import carer_hours_share as view_render
from rotessa.domain import carer_hours_share as share_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the carer hours share report."""
    parser = common.add_window(
        actions, "carer-hours-share", "how much of the delivered care each carer did", handle_hours
    )
    common.add_csv(parser)


def handle_hours(ctx: CliContext, args: argparse.Namespace) -> int:
    report = share_rules.carer_hours_share(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "carer": row.carer_reference,
                "name": row.carer_name,
                "visits": row.visits,
                "minutes": row.minutes,
                "share_bp": report.share_bp(row),
            }
            for row in report.carers
        ],
        view_render.carer_hours_share_csv(report)
        if args.csv
        else view_render.carer_hours_share_text(report),
    )
    return 0
