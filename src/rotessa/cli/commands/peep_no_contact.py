"""The handler for the refuge plans with nobody to ring."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import peep_no_contact as view_render
from rotessa.domain import peep_no_contact as contact_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the peep no contact report."""
    parser = actions.add_parser("peep-no-contact", help="which refuge plans name nobody to ring")
    common.add_json(parser)
    common.add_csv(parser)
    parser.set_defaults(handler=handle_peep_no_contact)


def handle_peep_no_contact(ctx: CliContext, args: argparse.Namespace) -> int:
    report = contact_rules.peep_no_contact(ctx.database)
    ctx.emit(
        [
            {
                "client_reference": row.client_reference,
                "client_name": row.client_name,
                "reviewed_on": row.reviewed_on.isoformat(),
                "has_name": row.has_name,
                "has_phone": row.has_phone,
            }
            for row in report.rows
        ],
        view_render.peep_no_contact_csv(report)
        if args.csv
        else view_render.peep_no_contact_text(report),
    )
    return 0
