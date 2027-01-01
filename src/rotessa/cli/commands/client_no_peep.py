"""The handler for the active clients with no evacuation plan."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import client_no_peep as view_render
from rotessa.domain import client_no_peep as peep_rules


def handle_client_no_peep(ctx: CliContext, args: argparse.Namespace) -> int:
    report = peep_rules.client_no_peep(ctx.database)
    common.emit_table(ctx, args, view_render.client_no_peep_table(report))
    return 0


register = common.report(
    "client-no-peep",
    "which active clients have no evacuation plan",
    handle_client_no_peep,
)
