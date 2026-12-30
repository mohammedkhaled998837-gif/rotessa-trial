"""The handler for the clients with no risk assessment at all."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import risk_none as view_render
from rotessa.domain import risk_none as none_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the risk none report."""
    parser = actions.add_parser(
        "risk-none", help="which clients have no risk assessment on record at all"
    )
    common.add_json(parser)
    common.add_csv(parser)
    parser.set_defaults(handler=handle_risk_none)


def handle_risk_none(ctx: CliContext, args: argparse.Namespace) -> int:
    report = none_rules.risk_none(ctx.database)
    ctx.emit(
        [{"client_reference": row.client_reference} for row in report.rows],
        view_render.risk_none_csv(report) if args.csv else view_render.risk_none_text(report),
    )
    return 0
