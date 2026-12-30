"""The handler for what each client makes, once the pay is taken off."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import client_margin as view_render
from rotessa.domain import client_margin as margin_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the client margin report."""
    parser = common.add_window(
        actions, "client-margin", "what each client makes once the pay is off", handle_client_margin
    )
    common.add_csv(parser)


def handle_client_margin(ctx: CliContext, args: argparse.Namespace) -> int:
    report = margin_rules.client_margin(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "client": row.client_reference,
                "name": row.client_name,
                "billed_cents": row.billed_cents,
                "pay_cents": row.pay_cents,
                "margin_cents": row.margin_cents,
                "margin_bp": row.margin_bp,
            }
            for row in report.clients
        ],
        view_render.client_margin_csv(report)
        if args.csv
        else view_render.client_margin_text(report),
    )
    return 0
