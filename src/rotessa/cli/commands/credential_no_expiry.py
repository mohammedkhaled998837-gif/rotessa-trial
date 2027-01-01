"""The handler for the clearances with no expiry."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import credential_no_expiry as view_render
from rotessa.domain import credential_no_expiry as expiry_rules


def handle_credential_no_expiry(ctx: CliContext, args: argparse.Namespace) -> int:
    report = expiry_rules.credential_no_expiry(ctx.database)
    common.emit_table(ctx, args, view_render.credential_no_expiry_table(report))
    return 0


register = common.report(
    "credential-no-expiry",
    "which clearances carry no expiry date",
    handle_credential_no_expiry,
)
