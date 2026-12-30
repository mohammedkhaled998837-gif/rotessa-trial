"""The handler for payments received after the balance was written off."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import payment_after_write_off as view_render
from rotessa.domain import payment_after_write_off as payment_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the payment after write off report."""
    parser = common.add_window(
        actions,
        "payment-after-write-off",
        "which payments arrived after the balance was written off",
        handle_payment_after_write_off,
    )
    common.add_csv(parser)


def handle_payment_after_write_off(ctx: CliContext, args: argparse.Namespace) -> int:
    report = payment_rules.payment_after_write_off(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "payment_id": row.payment_id,
                "number": row.number,
                "funder_reference": row.funder_reference,
                "amount_cents": row.amount_cents,
                "received_on": row.received_on.isoformat(),
                "written_off_on": row.written_off_on.isoformat(),
                "days_late": row.days_late,
            }
            for row in report.rows
        ],
        view_render.payment_after_write_off_csv(report)
        if args.csv
        else view_render.payment_after_write_off_text(report),
    )
    return 0
