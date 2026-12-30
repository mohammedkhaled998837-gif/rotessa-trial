"""The handler for the care that ran over and was never billed."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import visit_overruns as view_render
from rotessa.domain import visit_overruns as overrun_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the overrun report."""
    parser = common.add_window(
        actions,
        "visit-overruns",
        "visits that ran over their booking, and the unbilled care",
        handle_visit_overruns,
    )
    common.add_csv(parser)


def handle_visit_overruns(ctx: CliContext, args: argparse.Namespace) -> int:
    report = overrun_rules.visit_overruns(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "client": row.client_reference,
                "name": row.client_name,
                "visits": row.visits,
                "extra_minutes": row.extra_minutes,
                "value_cents": row.value_cents,
            }
            for row in report.clients
        ],
        view_render.visit_overruns_csv(report)
        if args.csv
        else view_render.visit_overruns_text(report),
    )
    return 0
