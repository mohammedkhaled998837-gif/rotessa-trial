"""The handler for how much of each funder's billing is held back."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import retention_share as view_render
from rotessa.domain import retention_share as share_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the retention share report."""
    parser = common.add_window(
        actions, "retention-share", "how much of each funder's billing is held back", handle_held
    )
    common.add_csv(parser)


def handle_held(ctx: CliContext, args: argparse.Namespace) -> int:
    report = share_rules.retention_share(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "funder": row.funder_reference,
                "retained_cents": row.retained_cents,
                "billed_cents": row.billed_cents,
                "share_bp": row.share_bp,
            }
            for row in report.funders
        ],
        view_render.retention_share_csv(report)
        if args.csv
        else view_render.retention_share_text(report),
    )
    return 0
