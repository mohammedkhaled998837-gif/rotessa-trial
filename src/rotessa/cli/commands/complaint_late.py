"""The handler for the complaints answered past the target."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import complaint_late as view_render
from rotessa.domain import complaint_late as late_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the complaint late report."""
    parser = common.add_window(
        actions,
        "complaint-late",
        "which complaints were answered past the target, and by how many days",
        handle_complaint_late,
    )
    parser.add_argument("--target-days", type=int, default=late_rules.DEFAULT_TARGET_DAYS)
    common.add_csv(parser)


def handle_complaint_late(ctx: CliContext, args: argparse.Namespace) -> int:
    report = late_rules.complaint_late(
        ctx.database, start=args.start, end=args.end, target_days=args.target_days
    )
    common.emit_table(ctx, args, view_render.complaint_late_table(report))
    return 0
