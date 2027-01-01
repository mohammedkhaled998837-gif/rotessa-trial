"""The handler for the funders with no weekly cap."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import funder_no_cap as view_render
from rotessa.domain import funder_no_cap as cap_rules


def handle_funder_no_cap(ctx: CliContext, args: argparse.Namespace) -> int:
    report = cap_rules.funder_no_cap(ctx.database, as_of=ctx.clock.today())
    common.emit_table(ctx, args, view_render.funder_no_cap_table(report))
    return 0


register = common.report(
    "funder-no-cap",
    "which funders have no weekly cap",
    handle_funder_no_cap,
)
