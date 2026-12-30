"""The handler for how the money arrives."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import payment_methods as view_render
from rotessa.domain import payment_methods as method_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the payment methods report."""
    parser = common.add_window(
        actions, "payment-methods", "how the money actually arrives", handle_payment_methods
    )
    common.add_csv(parser)


def handle_payment_methods(ctx: CliContext, args: argparse.Namespace) -> int:
    mix = method_rules.payment_methods(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "method": row.method,
                "payments": row.payments,
                "amount_cents": row.amount_cents,
                "share_bp": mix.share_bp(row),
            }
            for row in mix.methods
        ],
        view_render.payment_methods_csv(mix) if args.csv else view_render.payment_methods_text(mix),
    )
    return 0
