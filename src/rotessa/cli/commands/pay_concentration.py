"""The handler for how concentrated the wage bill is."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import pay_concentration as view_render
from rotessa.domain import pay_concentration as pay_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the pay concentration report."""
    parser = common.add_window(
        actions, "pay-concentration", "how much of the wage bill one carer carries", handle_pay
    )
    common.add_csv(parser)


def handle_pay(ctx: CliContext, args: argparse.Namespace) -> int:
    report = pay_rules.pay_concentration(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "carer": row.carer_reference,
                "name": row.carer_name,
                "runs": row.lines,
                "minutes": row.minutes,
                "amount_cents": row.amount_cents,
                "share_bp": report.share_bp(row),
            }
            for row in report.carers
        ],
        view_render.pay_concentration_csv(report)
        if args.csv
        else view_render.pay_concentration_text(report),
    )
    return 0
