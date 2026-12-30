"""The handler for visits booked on a day their carer cannot work."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import visit_on_carer_unavailability as view_render
from rotessa.domain import visit_on_carer_unavailability as unavailability_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the visit on carer unavailability report."""
    parser = common.add_window(
        actions,
        "visit-on-carer-unavailability",
        "which visits are booked on a day their carer cannot work",
        handle_visit_on_carer_unavailability,
    )
    common.add_csv(parser)


def handle_visit_on_carer_unavailability(ctx: CliContext, args: argparse.Namespace) -> int:
    report = unavailability_rules.visit_on_carer_unavailability(
        ctx.database, start=args.start, end=args.end
    )
    ctx.emit(
        [
            {
                "visit_id": row.visit_id,
                "visit_date": row.visit_date.isoformat(),
                "carer_reference": row.carer_reference,
                "client_reference": row.client_reference,
                "starts_on": row.starts_on.isoformat(),
                "ends_on": row.ends_on.isoformat(),
                "reason": row.reason,
            }
            for row in report.rows
        ],
        view_render.visit_on_carer_unavailability_csv(report)
        if args.csv
        else view_render.visit_on_carer_unavailability_text(report),
    )
    return 0
