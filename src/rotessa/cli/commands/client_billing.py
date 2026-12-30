"""The handler for what each client brought in."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import client_billing as view_render
from rotessa.domain import client_billing as billing_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the client billing report."""
    parser = common.add_window(
        actions, "client-billing", "what each client was billed", handle_client_billing
    )
    common.add_csv(parser)


def handle_client_billing(ctx: CliContext, args: argparse.Namespace) -> int:
    report = billing_rules.client_billing(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "client": row.client_reference,
                "lines": row.lines,
                "minutes": row.minutes,
                "amount_cents": row.amount_cents,
                "rate_cents": row.rate_cents,
            }
            for row in report.clients
        ],
        view_render.client_billing_csv(report)
        if args.csv
        else view_render.client_billing_text(report),
    )
    return 0
