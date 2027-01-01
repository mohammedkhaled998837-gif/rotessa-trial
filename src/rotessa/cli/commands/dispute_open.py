"""The handler for the invoices held in open queries."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import dispute_open as view_render
from rotessa.domain import dispute_open as open_rules


def handle_dispute_open(ctx: CliContext, args: argparse.Namespace) -> int:
    as_of = args.as_of or ctx.clock.today()
    report = open_rules.dispute_open(ctx.database, as_of=as_of)
    common.emit_table(ctx, args, view_render.dispute_open_table(report))
    return 0


register = common.report(
    "dispute-open",
    "which invoices are held in an open query, and for how long",
    handle_dispute_open,
    dates="as-of",
)
