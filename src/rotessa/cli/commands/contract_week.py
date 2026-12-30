"""The handler for contract weeks measured against their floor."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import contract_week as view_render
from rotessa.domain import contract_week as week_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the contract week report."""
    parser = actions.add_parser(
        "contract-week", help="which contracts fell short of their weekly floor"
    )
    parser.add_argument("--week", required=True, type=common.iso_date, help="the Monday to read")
    common.add_json(parser)
    common.add_csv(parser)
    parser.set_defaults(handler=handle_contract_week)


def handle_contract_week(ctx: CliContext, args: argparse.Namespace) -> int:
    report = week_rules.contract_week(ctx.database, week_start=args.week)
    ctx.emit(
        [
            {
                "funder_reference": row.funder_reference,
                "funder_name": row.funder_name,
                "week_start": report.week_start.isoformat(),
                "minimum_minutes": row.minimum_minutes,
                "delivered_minutes": row.delivered_minutes,
                "shortfall_minutes": row.shortfall_minutes,
            }
            for row in report.rows
        ],
        view_render.contract_week_csv(report)
        if args.csv
        else view_render.contract_week_text(report),
    )
    return 0
