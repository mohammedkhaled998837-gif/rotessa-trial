"""The handler for disputes resolved before they were opened."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import dispute_resolved_before_opened as view_render
from rotessa.domain import dispute_resolved_before_opened as dispute_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the dispute resolved before opened report."""
    parser = common.add_window(
        actions,
        "dispute-resolved-before-opened",
        "which queries were resolved before they were opened",
        handle_dispute_resolved_before_opened,
    )
    common.add_csv(parser)


def handle_dispute_resolved_before_opened(ctx: CliContext, args: argparse.Namespace) -> int:
    report = dispute_rules.dispute_resolved_before_opened(
        ctx.database, start=args.start, end=args.end
    )
    ctx.emit(
        [
            {
                "dispute_id": row.dispute_id,
                "number": row.number,
                "funder_reference": row.funder_reference,
                "amount_cents": row.amount_cents,
                "opened_on": row.opened_on.isoformat(),
                "resolved_on": row.resolved_on.isoformat(),
                "days_backwards": row.days_backwards,
            }
            for row in report.rows
        ],
        view_render.dispute_resolved_before_opened_csv(report)
        if args.csv
        else view_render.dispute_resolved_before_opened_text(report),
    )
    return 0
