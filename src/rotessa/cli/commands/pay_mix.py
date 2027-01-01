"""The handler for the pay run split between employed staff and bank."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import pay_mix as view_render
from rotessa.domain import pay_mix as mix_rules


def handle_pay_mix(ctx: CliContext, args: argparse.Namespace) -> int:
    mix = mix_rules.pay_mix(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "month": month.month_start.isoformat()[:7],
                "employed_cents": month.employed_cents,
                "bank_cents": month.bank_cents,
                "employed_minutes": month.employed_minutes,
                "bank_minutes": month.bank_minutes,
                "bank_share_bp": month.bank_share_bp,
            }
            for month in mix.months
        ],
        view_render.pay_mix_csv(mix) if args.csv else view_render.pay_mix_text(mix),
    )
    return 0


register = common.report(
    "pay-mix",
    "the pay run split between employed staff and bank",
    handle_pay_mix,
    dates="window",
)
