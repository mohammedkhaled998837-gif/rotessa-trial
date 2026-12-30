"""The handler for how much of each funder's billing arrived."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import funder_collection as view_render
from rotessa.domain import funder_collection as collection_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the funder collection report."""
    parser = common.add_window(
        actions, "funder-collection", "how much of each funder's billing arrived", handle_collection
    )
    common.add_csv(parser)


def handle_collection(ctx: CliContext, args: argparse.Namespace) -> int:
    report = collection_rules.funder_collection(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "funder": row.funder_reference,
                "issued_cents": row.issued_cents,
                "collected_cents": row.collected_cents,
                "share_bp": row.share_bp,
            }
            for row in report.funders
        ],
        view_render.funder_collection_csv(report)
        if args.csv
        else view_render.funder_collection_text(report),
    )
    return 0
