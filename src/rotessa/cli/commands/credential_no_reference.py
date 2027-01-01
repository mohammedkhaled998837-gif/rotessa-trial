"""The handler for the clearances with no number."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import credential_no_reference as view_render
from rotessa.domain import credential_no_reference as reference_rules


def handle_credential_no_reference(ctx: CliContext, args: argparse.Namespace) -> int:
    report = reference_rules.credential_no_reference(ctx.database)
    common.emit_table(ctx, args, view_render.credential_no_reference_table(report))
    return 0


register = common.report(
    "credential-no-reference",
    "which clearances carry no number",
    handle_credential_no_reference,
)
