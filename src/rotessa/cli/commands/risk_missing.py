"""The handler for the clients with no risk assessment of a kind."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import risk_missing as view_render
from rotessa.domain import risk_missing as missing_rules
from rotessa.specs.enums import RiskKind


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the risk missing report."""
    parser = actions.add_parser(
        "risk-missing", help="which clients have no risk assessment of a kind on record"
    )
    parser.add_argument("--kind", type=common.enum_type(RiskKind, "kind"), required=True)
    common.add_json(parser)
    common.add_csv(parser)
    parser.set_defaults(handler=handle_risk_missing)


def handle_risk_missing(ctx: CliContext, args: argparse.Namespace) -> int:
    report = missing_rules.risk_missing(ctx.database, kind=args.kind)
    ctx.emit(
        [{"client_reference": row.client_reference} for row in report.rows],
        view_render.risk_missing_csv(report) if args.csv else view_render.risk_missing_text(report),
    )
    return 0
