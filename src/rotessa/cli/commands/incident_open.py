"""The handler for the incidents nobody has closed."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import incident_open as view_render
from rotessa.domain import incident_open as open_rules


def handle_incident_open(ctx: CliContext, args: argparse.Namespace) -> int:
    as_of = args.as_of or ctx.clock.today()
    report = open_rules.incident_open(ctx.database, as_of=as_of)
    common.emit_table(ctx, args, view_render.incident_open_table(report))
    return 0


register = common.report(
    "incident-open",
    "which incidents are still open, and how long they have been open",
    handle_incident_open,
    dates="as-of",
)
