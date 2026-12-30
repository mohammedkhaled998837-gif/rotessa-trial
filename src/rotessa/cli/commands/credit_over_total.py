"""The handler for invoices credited past their total."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import credit_over_total as view_render
from rotessa.domain import credit_over_total as credit_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the credit over total report."""
    parser = common.add_window(
        actions,
        "credit-over-total",
        "which invoices were credited for more than they ask for",
        handle_credit_over_total,
    )
    common.add_csv(parser)


def handle_credit_over_total(ctx: CliContext, args: argparse.Namespace) -> int:
    report = credit_rules.credit_over_total(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "invoice_id": row.invoice_id,
                "number": row.number,
                "funder_reference": row.funder_reference,
                "total_cents": row.total_cents,
                "credited_cents": row.credited_cents,
                "excess_cents": row.excess_cents,
            }
            for row in report.rows
        ],
        view_render.credit_over_total_csv(report)
        if args.csv
        else view_render.credit_over_total_text(report),
    )
    return 0
