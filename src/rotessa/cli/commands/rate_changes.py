"""The handler for the rate changes made in a window."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import rate_changes as view_render
from rotessa.domain import rate_changes as change_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the rate changes report."""
    parser = common.add_window(
        actions, "rate-changes", "the rate changes made in the window", handle_rate_changes
    )
    parser.add_argument(
        "--side",
        choices=list(change_rules.SIDES),
        default="funder",
        help="which side of the agency to read (default: funder)",
    )
    common.add_csv(parser)


def handle_rate_changes(ctx: CliContext, args: argparse.Namespace) -> int:
    report = change_rules.rate_changes(ctx.database, start=args.start, end=args.end, side=args.side)
    ctx.emit(
        [
            {
                "reference": row.reference,
                "name": row.name,
                "effective_from": row.effective_from.isoformat(),
                "previous_cents": row.previous_cents,
                "rate_cents": row.rate_cents,
                "change_cents": row.change_cents,
                "change_bp": row.change_bp,
            }
            for row in report.rows
        ],
        view_render.rate_changes_csv(report) if args.csv else view_render.rate_changes_text(report),
    )
    return 0
