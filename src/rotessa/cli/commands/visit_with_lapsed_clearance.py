"""The handler for the visits on lapsed clearances."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import visit_with_lapsed_clearance as view_render
from rotessa.domain import visit_with_lapsed_clearance as clearance_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the visit with lapsed clearance report."""
    parser = common.add_window(
        actions,
        "visit-with-lapsed-clearance",
        "which delivered visits ran on a clearance that had expired",
        handle_visit_with_lapsed_clearance,
    )
    common.add_csv(parser)


def handle_visit_with_lapsed_clearance(ctx: CliContext, args: argparse.Namespace) -> int:
    report = clearance_rules.visit_with_lapsed_clearance(
        ctx.database, start=args.start, end=args.end
    )
    ctx.emit(
        [
            {
                "visit_id": row.visit_id,
                "carer_reference": row.carer_reference,
                "client_reference": row.client_reference,
                "visit_date": row.visit_date.isoformat(),
                "kind": row.kind,
                "expired_on": row.expired_on.isoformat(),
                "days_lapsed": row.days_lapsed,
            }
            for row in report.rows
        ],
        view_render.visit_with_lapsed_clearance_csv(report)
        if args.csv
        else view_render.visit_with_lapsed_clearance_text(report),
    )
    return 0
