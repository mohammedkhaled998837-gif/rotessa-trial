"""The handler for how much of each funder's billing was corrected away."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import credit_share as view_render
from rotessa.domain import credit_share as share_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the credit share report."""
    parser = common.add_window(
        actions,
        "credit-share",
        "how much of each funder's billing was corrected away",
        handle_credit,
    )
    common.add_csv(parser)


def handle_credit(ctx: CliContext, args: argparse.Namespace) -> int:
    report = share_rules.credit_share(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "funder": row.funder_reference,
                "notes": row.notes,
                "credited_cents": row.credited_cents,
                "billed_cents": row.billed_cents,
                "share_bp": row.share_bp,
            }
            for row in report.funders
        ],
        view_render.credit_share_csv(report) if args.csv else view_render.credit_share_text(report),
    )
    return 0
