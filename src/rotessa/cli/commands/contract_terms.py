"""The handler for what each contract's terms are."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import contract_terms as view_render
from rotessa.domain import contract_terms as term_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the contract terms report."""
    parser = actions.add_parser(
        "contract-terms", help="what each contract's terms are, in one place"
    )
    parser.add_argument("--as-of", type=common.iso_date)
    common.add_json(parser)
    common.add_csv(parser)
    parser.set_defaults(handler=handle_contract_terms)


def handle_contract_terms(ctx: CliContext, args: argparse.Namespace) -> int:
    as_of = args.as_of or ctx.clock.today()
    report = term_rules.contract_terms(ctx.database, as_of=as_of)
    ctx.emit(
        [
            {
                "funder_reference": row.funder_reference,
                "funder_name": row.funder_name,
                "status": row.status,
                "hourly_rate_cents": row.hourly_rate_cents,
                "funded_minutes_per_week": row.funded_minutes_per_week,
                "payment_terms_days": row.payment_terms_days,
                "retained_bp": row.retained_bp,
                "arrears_limit_cents": row.arrears_limit_cents,
                "weekly_value_cents": row.weekly_value_cents,
            }
            for row in report.rows
        ],
        view_render.contract_terms_csv(report)
        if args.csv
        else view_render.contract_terms_text(report),
    )
    return 0
