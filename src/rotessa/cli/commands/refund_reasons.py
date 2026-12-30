"""The handler for what went back to funders by reason."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import refund_reasons as view_render
from rotessa.domain import refund_reasons as reason_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the refund reasons report."""
    parser = common.add_window(
        actions,
        "refund-reasons",
        "what was sent back to funders, by the reason written down, month by month",
        handle_refund_reasons,
    )
    common.add_csv(parser)


def handle_refund_reasons(ctx: CliContext, args: argparse.Namespace) -> int:
    report = reason_rules.refund_reasons(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "month": row.month_start.isoformat()[:7],
                "reason": row.reason,
                "refunds": row.refunds,
                "amount_cents": row.amount_cents,
                "month_total_cents": row.month_total_cents,
                "share": round(row.share, 3),
            }
            for row in report.rows
        ],
        view_render.refund_reasons_csv(report)
        if args.csv
        else view_render.refund_reasons_text(report),
    )
    return 0
