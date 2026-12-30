"""The handler for visits dated after the contract that funds them ended."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import visit_after_contract as view_render
from rotessa.domain import visit_after_contract as after_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the visits after a contract ended report."""
    parser = common.add_window(
        actions,
        "visit-after-contract",
        "visits dated after the contract that funds them ended",
        handle_visit_after_contract,
    )
    common.add_csv(parser)


def handle_visit_after_contract(ctx: CliContext, args: argparse.Namespace) -> int:
    report = after_rules.visits_after_contract(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "visit_id": row.visit_id,
                "client_reference": row.client_reference,
                "funder_reference": row.funder_reference,
                "visit_date": row.visit_date.isoformat(),
                "ends_on": row.ends_on.isoformat(),
                "days_after": row.days_after,
                "state": row.state,
                "minutes_delivered": row.minutes_delivered,
            }
            for row in report.rows
        ],
        view_render.visit_after_contract_csv(report)
        if args.csv
        else view_render.visit_after_contract_text(report),
    )
    return 0
