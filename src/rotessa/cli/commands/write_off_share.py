"""The handler for how much of the billing was given up on."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import write_off_share as view_render
from rotessa.domain import write_off_share as share_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the write-off share report."""
    parser = common.add_window(
        actions, "write-off-share", "how much of the billing was given up on", handle_write_off
    )
    common.add_csv(parser)


def handle_write_off(ctx: CliContext, args: argparse.Namespace) -> int:
    report = share_rules.write_off_share(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "month": month.month_start.isoformat()[:7],
                "write_offs": month.write_offs,
                "written_off_cents": month.written_off_cents,
                "billed_cents": month.billed_cents,
                "share_bp": month.share_bp,
            }
            for month in report.months
        ],
        view_render.write_off_share_csv(report)
        if args.csv
        else view_render.write_off_share_text(report),
    )
    return 0
