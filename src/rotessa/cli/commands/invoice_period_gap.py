"""The handler for the unbilled stretches between invoices."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import invoice_period_gap as view_render
from rotessa.domain import invoice_period_gap as gap_rules


def handle_invoice_period_gap(ctx: CliContext, args: argparse.Namespace) -> int:
    report = gap_rules.invoice_period_gap(ctx.database)
    common.emit_table(ctx, args, view_render.invoice_period_gap_table(report))
    return 0


register = common.report(
    "invoice-period-gap",
    "which days between two invoices were never billed",
    handle_invoice_period_gap,
)
