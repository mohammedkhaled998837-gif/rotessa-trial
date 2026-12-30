"""The handler for what came off the invoices by reason."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import credit_reasons as view_render
from rotessa.domain import credit_reasons as reason_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the credit reasons report."""
    parser = common.add_window(
        actions,
        "credit-reasons",
        "what came off the invoices, by the reason written down, month by month",
        handle_credit_reasons,
    )
    common.add_csv(parser)


def handle_credit_reasons(ctx: CliContext, args: argparse.Namespace) -> int:
    report = reason_rules.credit_reasons(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "month": row.month_start.isoformat()[:7],
                "reason": row.reason,
                "notes": row.notes,
                "amount_cents": row.amount_cents,
                "month_total_cents": row.month_total_cents,
                "share": round(row.share, 3),
            }
            for row in report.rows
        ],
        view_render.credit_reasons_csv(report)
        if args.csv
        else view_render.credit_reasons_text(report),
    )
    return 0
