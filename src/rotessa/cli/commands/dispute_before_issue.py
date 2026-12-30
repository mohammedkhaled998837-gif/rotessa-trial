"""The handler for disputes raised before their invoice existed."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import dispute_before_issue as view_render
from rotessa.domain import dispute_before_issue as dispute_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the dispute before issue report."""
    parser = common.add_window(
        actions,
        "dispute-before-issue",
        "which disputes were opened before their invoice was issued",
        handle_dispute_before_issue,
    )
    common.add_csv(parser)


def handle_dispute_before_issue(ctx: CliContext, args: argparse.Namespace) -> int:
    report = dispute_rules.dispute_before_issue(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "dispute_id": row.dispute_id,
                "number": row.number,
                "funder_reference": row.funder_reference,
                "amount_cents": row.amount_cents,
                "opened_on": row.opened_on.isoformat(),
                "issued_on": row.issued_on.isoformat(),
                "days_early": row.days_early,
            }
            for row in report.rows
        ],
        view_render.dispute_before_issue_csv(report)
        if args.csv
        else view_render.dispute_before_issue_text(report),
    )
    return 0
