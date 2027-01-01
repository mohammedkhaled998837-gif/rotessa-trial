"""The handler for the active carers with no credential."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import credential_none as view_render
from rotessa.domain import credential_none as clearance_rules


def handle_credential_none(ctx: CliContext, args: argparse.Namespace) -> int:
    report = clearance_rules.credential_none(ctx.database)
    common.emit_table(ctx, args, view_render.credential_none_table(report))
    return 0


register = common.report(
    "credential-none",
    "which active carers hold no credential",
    handle_credential_none,
)
