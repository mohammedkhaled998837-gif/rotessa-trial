"""The handler for the refuge plans with no way out."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import peep_no_exits as view_render
from rotessa.domain import peep_no_exits as exits_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the peep no exits report."""
    parser = actions.add_parser(
        "peep-no-exits", help="which refuge plans do not say how to get out"
    )
    common.add_json(parser)
    common.add_csv(parser)
    parser.set_defaults(handler=handle_peep_no_exits)


def handle_peep_no_exits(ctx: CliContext, args: argparse.Namespace) -> int:
    report = exits_rules.peep_no_exits(ctx.database)
    ctx.emit(
        [
            {
                "client_reference": row.client_reference,
                "client_name": row.client_name,
                "reviewed_on": row.reviewed_on.isoformat(),
                "lives_alone": row.lives_alone,
                "has_key_access": row.has_key_access,
            }
            for row in report.rows
        ],
        view_render.peep_no_exits_csv(report)
        if args.csv
        else view_render.peep_no_exits_text(report),
    )
    return 0
