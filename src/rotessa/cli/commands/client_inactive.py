"""The handler for the clients with nothing in the window."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import client_inactive as view_render
from rotessa.domain import client_inactive as inactive_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the client inactive report."""
    parser = common.add_window(
        actions,
        "client-inactive",
        "which clients on the books had no visit at all in the window",
        handle_client_inactive,
    )
    common.add_csv(parser)


def handle_client_inactive(ctx: CliContext, args: argparse.Namespace) -> int:
    report = inactive_rules.client_inactive(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [{"client_reference": row.client_reference} for row in report.rows],
        view_render.client_inactive_csv(report)
        if args.csv
        else view_render.client_inactive_text(report),
    )
    return 0
