"""The handler for the contracts with no payment terms."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import funder_no_terms as view_render
from rotessa.domain import funder_no_terms as terms_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the funder no terms report."""
    parser = actions.add_parser(
        "funder-no-terms", help="which active contracts agree no days to pay"
    )
    common.add_json(parser)
    common.add_csv(parser)
    parser.set_defaults(handler=handle_funder_no_terms)


def handle_funder_no_terms(ctx: CliContext, args: argparse.Namespace) -> int:
    report = terms_rules.funder_no_terms(ctx.database, as_of=ctx.clock.today())
    ctx.emit(
        [
            {
                "funder_reference": row.funder_reference,
                "funder_name": row.funder_name,
                "hourly_rate_cents": row.hourly_rate_cents,
                "funded_minutes_per_week": row.funded_minutes_per_week,
            }
            for row in report.rows
        ],
        view_render.funder_no_terms_csv(report)
        if args.csv
        else view_render.funder_no_terms_text(report),
    )
    return 0
