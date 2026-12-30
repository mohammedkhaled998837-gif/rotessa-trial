"""The handler for what the bank hours cost over the employed ones."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import bank_premium as view_render
from rotessa.domain import bank_premium as premium_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the bank premium report."""
    parser = common.add_window(
        actions,
        "bank-premium",
        "what the bank hours cost over the employed ones, month by month",
        handle_bank_premium,
    )
    common.add_csv(parser)


def handle_bank_premium(ctx: CliContext, args: argparse.Namespace) -> int:
    report = premium_rules.bank_premium(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "month": month.month_start.isoformat()[:7],
                "employed_cents": month.employed_cents,
                "employed_minutes": month.employed_minutes,
                "bank_cents": month.bank_cents,
                "bank_minutes": month.bank_minutes,
                "employed_per_hour_cents": month.employed_per_hour_cents,
                "bank_per_hour_cents": month.bank_per_hour_cents,
                "premium_cents": month.premium_cents,
                "premium_paid_cents": month.premium_paid_cents,
            }
            for month in report.months
        ],
        view_render.bank_premium_csv(report) if args.csv else view_render.bank_premium_text(report),
    )
    return 0
