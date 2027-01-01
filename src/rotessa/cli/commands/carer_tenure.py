"""The handler for how long each carer has been on the books."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import carer_tenure as view_render
from rotessa.domain import carer_tenure as tenure_rules


def handle_carer_tenure(ctx: CliContext, args: argparse.Namespace) -> int:
    report = tenure_rules.carer_tenure(
        ctx.database, start=args.start, end=args.end, zone=ctx.clock.zone()
    )
    common.emit_table(ctx, args, view_render.carer_tenure_table(report))
    return 0


register = common.report(
    "carer-tenure",
    "how long each carer has been on the books, and what they delivered",
    handle_carer_tenure,
    dates="window",
)
