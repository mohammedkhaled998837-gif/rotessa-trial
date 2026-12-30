"""The handler for what each carer's work earns over its pay."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import carer_margin as view_render
from rotessa.domain import carer_margin as margin_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the carer margin report."""
    parser = common.add_window(
        actions, "carer-margin", "what each carer's work earns over its pay", handle_carer_margin
    )
    common.add_csv(parser)


def handle_carer_margin(ctx: CliContext, args: argparse.Namespace) -> int:
    report = margin_rules.carer_margins(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "carer_reference": row.carer_reference,
                "carer_name": row.carer_name,
                "delivered_minutes": row.delivered_minutes,
                "billed_cents": row.billed_cents,
                "pay_cents": row.pay_cents,
                "margin_cents": row.margin_cents,
                "margin_per_hour_cents": row.margin_per_hour_cents,
            }
            for row in report.rows
        ],
        view_render.carer_margin_csv(report) if args.csv else view_render.carer_margin_text(report),
    )
    return 0
