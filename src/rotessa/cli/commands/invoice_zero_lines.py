"""The handler for the invoice lines that bill nothing."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import invoice_zero_lines as view_render
from rotessa.domain import invoice_zero_lines as empty_rules


def handle_invoice_zero_lines(ctx: CliContext, args: argparse.Namespace) -> int:
    report = empty_rules.invoice_zero_lines(ctx.database)
    common.emit_table(ctx, args, view_render.invoice_zero_lines_table(report))
    return 0


register = common.report(
    "invoice-zero-lines",
    "which funded lines bill nothing",
    handle_invoice_zero_lines,
)
