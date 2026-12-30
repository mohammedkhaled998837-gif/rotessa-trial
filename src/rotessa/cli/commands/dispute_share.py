"""The handler for how much of each funder's billing is in dispute."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import dispute_share as view_render
from rotessa.domain import dispute_share as share_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the dispute share report."""
    parser = common.add_window(
        actions, "dispute-share", "how much of each funder's billing is in dispute", handle_dispute
    )
    common.add_csv(parser)


def handle_dispute(ctx: CliContext, args: argparse.Namespace) -> int:
    report = share_rules.dispute_share(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "funder": row.funder_reference,
                "disputes": row.disputes,
                "disputed_cents": row.disputed_cents,
                "billed_cents": row.billed_cents,
                "share_bp": row.share_bp,
            }
            for row in report.funders
        ],
        view_render.dispute_share_csv(report)
        if args.csv
        else view_render.dispute_share_text(report),
    )
    return 0
