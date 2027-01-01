"""The handler for the invoice lines that describe nothing."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import invoice_line_no_description as view_render
from rotessa.domain import invoice_line_no_description as description_rules


def handle_invoice_line_no_description(ctx: CliContext, args: argparse.Namespace) -> int:
    report = description_rules.invoice_line_no_description(ctx.database)
    common.emit_table(ctx, args, view_render.invoice_line_no_description_table(report))
    return 0


register = common.report(
    "invoice-line-no-description",
    "which invoice lines describe nothing",
    handle_invoice_line_no_description,
)
