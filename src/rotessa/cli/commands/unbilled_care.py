"""The handler for care that reached a client and never reached an invoice."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import unbilled_care as view_render
from rotessa.domain import unbilled_care as unbilled_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the unbilled care report."""
    parser = common.add_window(
        actions,
        "unbilled-care",
        "care that reached a client and never reached an invoice",
        handle_unbilled_care,
    )
    common.add_csv(parser)


def handle_unbilled_care(ctx: CliContext, args: argparse.Namespace) -> int:
    report = unbilled_rules.unbilled_care(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "client_reference": row.client_reference,
                "client_name": row.client_name,
                "delivered_minutes": row.delivered_minutes,
                "billed_minutes": row.billed_minutes,
                "unbilled_minutes": row.unbilled_minutes,
                "unbilled_value_cents": row.unbilled_value_cents,
            }
            for row in report.rows
        ],
        view_render.unbilled_care_csv(report)
        if args.csv
        else view_render.unbilled_care_text(report),
    )
    return 0
