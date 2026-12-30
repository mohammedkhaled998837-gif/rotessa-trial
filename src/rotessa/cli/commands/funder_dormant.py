"""The handler for the funders with nothing issued."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import funder_dormant as view_render
from rotessa.domain import funder_dormant as dormant_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the funder dormant report."""
    parser = common.add_window(
        actions,
        "funder-dormant",
        "which funders had no invoice issued in the window",
        handle_funder_dormant,
    )
    common.add_csv(parser)


def handle_funder_dormant(ctx: CliContext, args: argparse.Namespace) -> int:
    report = dormant_rules.funder_dormant(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [{"funder_reference": row.funder_reference} for row in report.rows],
        view_render.funder_dormant_csv(report)
        if args.csv
        else view_render.funder_dormant_text(report),
    )
    return 0
