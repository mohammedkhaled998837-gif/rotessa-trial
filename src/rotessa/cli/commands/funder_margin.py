"""The handler for what each contract actually makes."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import funder_margin as view_render
from rotessa.domain import funder_margin as margin_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the funder margin report."""
    parser = common.add_window(
        actions, "funder-margin", "what each contract makes", handle_funder_margin
    )
    common.add_csv(parser)


def handle_funder_margin(ctx: CliContext, args: argparse.Namespace) -> int:
    report = margin_rules.funder_margin(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "funder": row.funder_reference,
                "billed_cents": row.billed_cents,
                "pay_cents": row.pay_cents,
                "margin_cents": row.margin_cents,
                "margin_bp": row.margin_bp,
            }
            for row in report.funders
        ],
        view_render.funder_margin_csv(report)
        if args.csv
        else view_render.funder_margin_text(report),
    )
    return 0
