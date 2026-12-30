"""The handler for contracted hours against the rota."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import carer_contracts as view_render
from rotessa.domain import carer_contracts as contract_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the contracts report."""
    parser = common.add_window(
        actions,
        "carer-contracts",
        "each carer's contracted week against the rota",
        handle_carer_contracts,
    )
    common.add_csv(parser)


def handle_carer_contracts(ctx: CliContext, args: argparse.Namespace) -> int:
    report = contract_rules.carer_contracts(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "carer": row.carer_reference,
                "name": row.carer_name,
                "weeks": row.weeks,
                "contracted_minutes": row.contracted_minutes,
                "rostered_minutes": row.rostered_minutes,
                "difference_minutes": row.difference_minutes,
            }
            for row in report.carers
        ],
        view_render.carer_contracts_csv(report.carers)
        if args.csv
        else view_render.carer_contracts_text(report.carers, weeks=report.weeks),
    )
    return 0
