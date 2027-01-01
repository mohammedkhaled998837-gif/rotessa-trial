"""The handler for the paid pay lines with no reference."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import pay_no_reference as view_render
from rotessa.domain import pay_no_reference as reference_rules


def handle_pay_no_reference(ctx: CliContext, args: argparse.Namespace) -> int:
    report = reference_rules.pay_no_reference(ctx.database)
    common.emit_table(ctx, args, view_render.pay_no_reference_table(report))
    return 0


register = common.report(
    "pay-no-reference",
    "which paid lines carry no payment reference",
    handle_pay_no_reference,
)
