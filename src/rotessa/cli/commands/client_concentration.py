"""The handler for how much of the billing one client carries."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import client_concentration as view_render
from rotessa.domain import client_concentration as share_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the client concentration report."""
    parser = common.add_window(
        actions,
        "client-concentration",
        "how much of the billing one client carries",
        handle_client_concentration,
    )
    common.add_csv(parser)


def handle_client_concentration(ctx: CliContext, args: argparse.Namespace) -> int:
    report = share_rules.client_concentration(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "client_reference": row.client_reference,
                "billed_cents": row.billed_cents,
                "minutes": row.minutes,
                "share_bp": row.share_bp(total_cents=report.billed_cents),
            }
            for row in report.rows
        ],
        view_render.client_concentration_csv(report)
        if args.csv
        else view_render.client_concentration_text(report),
    )
    return 0
