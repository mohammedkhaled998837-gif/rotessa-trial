"""The handler for who is holding the supervision conversations."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import supervisor_load as view_render
from rotessa.domain import supervisor_load as load_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the supervisor load report."""
    parser = common.add_window(
        actions,
        "supervisor-load",
        "who holds the supervision conversations",
        handle_supervisor_load,
    )
    common.add_csv(parser)


def handle_supervisor_load(ctx: CliContext, args: argparse.Namespace) -> int:
    report = load_rules.supervisor_load(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "supervisor": row.supervisor,
                "conversations": row.conversations,
                "carers": row.carers,
            }
            for row in report.supervisors
        ],
        view_render.supervisor_load_csv(report)
        if args.csv
        else view_render.supervisor_load_text(report),
    )
    return 0
