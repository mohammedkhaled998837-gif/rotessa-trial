"""The handler for pay lines voided and still paid."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import pay_line_paid_after_void as view_render
from rotessa.domain import pay_line_paid_after_void as pay_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the pay line paid after void report."""
    parser = common.add_window(
        actions,
        "pay-line-paid-after-void",
        "which voided pay lines record the money as paid",
        handle_pay_line_paid_after_void,
    )
    common.add_csv(parser)


def handle_pay_line_paid_after_void(ctx: CliContext, args: argparse.Namespace) -> int:
    report = pay_rules.pay_line_paid_after_void(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "pay_line_id": row.pay_line_id,
                "carer_reference": row.carer_reference,
                "period_start": row.period_start.isoformat(),
                "period_end": row.period_end.isoformat(),
                "amount_cents": row.amount_cents,
                "paid_on": row.paid_on.isoformat(),
                "void_reason": row.void_reason,
            }
            for row in report.rows
        ],
        view_render.pay_line_paid_after_void_csv(report)
        if args.csv
        else view_render.pay_line_paid_after_void_text(report),
    )
    return 0
