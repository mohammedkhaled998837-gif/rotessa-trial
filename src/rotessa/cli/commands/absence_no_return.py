"""The handler for the absences with no return recorded."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import absence_no_return as view_render
from rotessa.domain import absence_no_return as return_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the absence no return report."""
    parser = common.add_window(
        actions,
        "absence-no-return",
        "which absences ended without a return to work being recorded",
        handle_absence_no_return,
    )
    parser.add_argument("--as-of", type=common.iso_date)
    common.add_csv(parser)


def handle_absence_no_return(ctx: CliContext, args: argparse.Namespace) -> int:
    as_of = args.as_of or ctx.clock.today()
    report = return_rules.absence_no_return(
        ctx.database, start=args.start, end=args.end, as_of=as_of
    )
    common.emit_table(ctx, args, view_render.absence_no_return_table(report))
    return 0
