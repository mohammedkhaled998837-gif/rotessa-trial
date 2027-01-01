"""The handler for the invoices past their due day."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import invoice_overdue as view_render
from rotessa.domain import invoice_overdue as overdue_rules


def handle_invoice_overdue(ctx: CliContext, args: argparse.Namespace) -> int:
    as_of = args.as_of or ctx.clock.today()
    report = overdue_rules.invoice_overdue(ctx.database, as_of=as_of)
    common.emit_table(ctx, args, view_render.invoice_overdue_table(report))
    return 0


register = common.report(
    "invoice-overdue",
    "which invoices are past their due day, and by how long",
    handle_invoice_overdue,
    dates="as-of",
)
