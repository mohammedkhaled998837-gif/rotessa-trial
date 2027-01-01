"""The handler for the clients with nobody to ring."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import client_no_contact as view_render
from rotessa.domain import client_no_contact as contact_rules


def handle_client_no_contact(ctx: CliContext, args: argparse.Namespace) -> int:
    report = contact_rules.client_no_contact(ctx.database)
    common.emit_table(ctx, args, view_render.client_no_contact_table(report))
    return 0


register = common.report(
    "client-no-contact",
    "which active clients have no emergency contact",
    handle_client_no_contact,
)
