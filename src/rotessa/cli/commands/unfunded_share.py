"""The handler for how much of the care given is beyond the cap."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import unfunded_share as view_render
from rotessa.domain import unfunded_share as share_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the unfunded share report."""
    parser = common.add_window(
        actions, "unfunded-share", "how much of the care given is beyond the cap", handle_share
    )
    common.add_csv(parser)


def handle_share(ctx: CliContext, args: argparse.Namespace) -> int:
    report = share_rules.unfunded_share(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "funder": row.funder_reference,
                "unfunded_minutes": row.unfunded_minutes,
                "delivered_minutes": row.delivered_minutes,
                "share_bp": row.share_bp,
            }
            for row in report.funders
        ],
        view_render.unfunded_share_csv(report)
        if args.csv
        else view_render.unfunded_share_text(report),
    )
    return 0
