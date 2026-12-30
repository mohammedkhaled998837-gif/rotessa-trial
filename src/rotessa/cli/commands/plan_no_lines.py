"""The handler for the active plans with no lines."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import plan_no_lines as view_render
from rotessa.domain import plan_no_lines as empty_plan_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the plan no lines report."""
    parser = actions.add_parser("plan-no-lines", help="which active plans generate no visits")
    common.add_json(parser)
    common.add_csv(parser)
    parser.set_defaults(handler=handle_plan_no_lines)


def handle_plan_no_lines(ctx: CliContext, args: argparse.Namespace) -> int:
    report = empty_plan_rules.plan_no_lines(ctx.database)
    ctx.emit(
        [
            {
                "plan_id": row.plan_id,
                "client_reference": row.client_reference,
                "client_name": row.client_name,
                "starts_on": row.starts_on.isoformat(),
                "version": row.version,
            }
            for row in report.rows
        ],
        view_render.plan_no_lines_csv(report)
        if args.csv
        else view_render.plan_no_lines_text(report),
    )
    return 0
