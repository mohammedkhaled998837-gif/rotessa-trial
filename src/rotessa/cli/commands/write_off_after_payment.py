"""The handler for write-offs booked on a paid invoice."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import write_off_after_payment as view_render
from rotessa.domain import write_off_after_payment as write_off_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the write off after payment report."""
    parser = common.add_window(
        actions,
        "write-off-after-payment",
        "which write-offs were booked on an invoice already paid in full",
        handle_write_off_after_payment,
    )
    common.add_csv(parser)


def handle_write_off_after_payment(ctx: CliContext, args: argparse.Namespace) -> int:
    report = write_off_rules.write_off_after_payment(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "write_off_id": row.write_off_id,
                "number": row.number,
                "funder_reference": row.funder_reference,
                "amount_cents": row.amount_cents,
                "written_off_on": row.written_off_on.isoformat(),
                "received_cents": row.received_cents,
                "total_cents": row.total_cents,
            }
            for row in report.rows
        ],
        view_render.write_off_after_payment_csv(report)
        if args.csv
        else view_render.write_off_after_payment_text(report),
    )
    return 0
