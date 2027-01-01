"""The handler for the clients with no postcode."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import client_no_postcode as view_render
from rotessa.domain import client_no_postcode as postcode_rules


def handle_client_no_postcode(ctx: CliContext, args: argparse.Namespace) -> int:
    report = postcode_rules.client_no_postcode(ctx.database)
    common.emit_table(ctx, args, view_render.client_no_postcode_table(report))
    return 0


register = common.report(
    "client-no-postcode",
    "which active clients have an address with no postcode",
    handle_client_no_postcode,
)
