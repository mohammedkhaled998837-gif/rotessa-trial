"""The handler for the carer documents that have run out."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import credential_lapsed as view_render
from rotessa.domain import credential_lapsed as lapsed_rules


def handle_credential_lapsed(ctx: CliContext, args: argparse.Namespace) -> int:
    as_of = args.as_of or ctx.clock.today()
    report = lapsed_rules.credential_lapsed(ctx.database, as_of=as_of)
    common.emit_table(ctx, args, view_render.credential_lapsed_table(report))
    return 0


register = common.report(
    "credential-lapsed",
    "which carer documents have run out, and by how long",
    handle_credential_lapsed,
    dates="as-of",
)
