"""The handler for the paid pay lines with no reference."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import pay_no_reference as view_render
from rotessa.domain import pay_no_reference as reference_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the unreferenced payment report."""
    parser = actions.add_parser(
        "pay-no-reference", help="which paid lines carry no payment reference"
    )
    common.add_json(parser)
    common.add_csv(parser)
    parser.set_defaults(handler=handle_pay_no_reference)


def handle_pay_no_reference(ctx: CliContext, args: argparse.Namespace) -> int:
    report = reference_rules.pay_no_reference(ctx.database)
    ctx.emit(
        [
            {
                "carer_reference": row.carer_reference,
                "carer_name": row.carer_name,
                "period_start": row.period_start.isoformat(),
                "period_end": row.period_end.isoformat(),
                "paid_on": row.paid_on.isoformat(),
                "amount_cents": row.amount_cents,
            }
            for row in report.rows
        ],
        view_render.pay_no_reference_csv(report)
        if args.csv
        else view_render.pay_no_reference_text(report),
    )
    return 0
