"""The handler for the clients with no number."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import client_no_telephone as view_render
from rotessa.domain import client_no_telephone as phone_rules


def handle_client_no_telephone(ctx: CliContext, args: argparse.Namespace) -> int:
    report = phone_rules.client_no_telephone(ctx.database)
    common.emit_table(ctx, args, view_render.client_no_telephone_table(report))
    return 0


register = common.report(
    "client-no-telephone",
    "which active clients have no telephone number",
    handle_client_no_telephone,
)
