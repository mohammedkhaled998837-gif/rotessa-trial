"""The handler for what the schedules put down for each month."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import instalment_due as view_render
from rotessa.domain import instalment_due as due_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the instalment due report."""
    parser = common.add_window(
        actions,
        "instalment-due",
        "what the schedules put down for each month, and how many invoices touch it",
        handle_instalment_due,
    )
    common.add_csv(parser)


def handle_instalment_due(ctx: CliContext, args: argparse.Namespace) -> int:
    report = due_rules.instalment_due(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "month": month.month_start.isoformat()[:7],
                "instalments": month.instalments,
                "invoices": month.invoices,
                "amount_cents": month.amount_cents,
                "average_cents": month.average_cents,
            }
            for month in report.months
        ],
        view_render.instalment_due_csv(report)
        if args.csv
        else view_render.instalment_due_text(report),
    )
    return 0
