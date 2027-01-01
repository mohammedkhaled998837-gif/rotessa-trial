"""The handler for how many clients each contract carries."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import funder_clients as view_render
from rotessa.domain import funder_clients as client_rules


def handle_funder_clients(ctx: CliContext, args: argparse.Namespace) -> int:
    as_of = args.as_of or ctx.clock.today()
    report = client_rules.funder_clients(ctx.database, as_of=as_of)
    common.emit_table(ctx, args, view_render.funder_clients_table(report))
    return 0


register = common.report(
    "funder-clients",
    "how many clients each contract carries, and what they are worth",
    handle_funder_clients,
    dates="as-of",
)
