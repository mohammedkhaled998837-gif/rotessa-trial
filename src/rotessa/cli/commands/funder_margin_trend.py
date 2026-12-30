"""The handler for what each contract made by month."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import funder_margin_trend as view_render
from rotessa.domain import funder_margin_trend as trend_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the funder margin trend report."""
    parser = common.add_window(
        actions,
        "funder-margin-trend",
        "what each contract made, month by month",
        handle_funder_margin_trend,
    )
    common.add_csv(parser)


def handle_funder_margin_trend(ctx: CliContext, args: argparse.Namespace) -> int:
    report = trend_rules.funder_margin_trend(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "funder_reference": row.funder_reference,
                "month": row.month_start.isoformat()[:7],
                "billed_cents": row.billed_cents,
                "pay_cents": row.pay_cents,
                "margin_cents": row.margin_cents,
            }
            for row in report.rows
        ],
        view_render.funder_margin_trend_csv(report)
        if args.csv
        else view_render.funder_margin_trend_text(report),
    )
    return 0
