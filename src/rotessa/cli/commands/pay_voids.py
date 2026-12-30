"""The handler for what was taken back off pay runs."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import pay_voids as view_render
from rotessa.domain import pay_voids as void_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the pay voids report."""
    parser = common.add_window(
        actions,
        "pay-voids",
        "what was taken back off pay runs each month, and why",
        handle_pay_voids,
    )
    common.add_csv(parser)


def handle_pay_voids(ctx: CliContext, args: argparse.Namespace) -> int:
    report = void_rules.pay_voids(
        ctx.database, start=args.start, end=args.end, zone=ctx.clock.zone()
    )
    ctx.emit(
        [
            {
                "month": month.month_start.isoformat()[:7],
                "lines": month.lines,
                "minutes": month.minutes,
                "amount_cents": month.amount_cents,
                "reasons": [{"reason": reason, "lines": count} for reason, count in month.reasons],
            }
            for month in report.months
        ],
        view_render.pay_voids_csv(report) if args.csv else view_render.pay_voids_text(report),
    )
    return 0
