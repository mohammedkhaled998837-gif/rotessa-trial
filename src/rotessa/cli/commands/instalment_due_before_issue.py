"""The handler for instalments due before their invoice was issued."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import instalment_due_before_issue as view_render
from rotessa.domain import instalment_due_before_issue as instalment_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the instalment due before issue report."""
    parser = common.add_window(
        actions,
        "instalment-due-before-issue",
        "which instalments fall due before their invoice was issued",
        handle_instalment_due_before_issue,
    )
    common.add_csv(parser)


def handle_instalment_due_before_issue(ctx: CliContext, args: argparse.Namespace) -> int:
    report = instalment_rules.instalment_due_before_issue(
        ctx.database, start=args.start, end=args.end
    )
    ctx.emit(
        [
            {
                "instalment_id": row.instalment_id,
                "number": row.number,
                "funder_reference": row.funder_reference,
                "sequence": row.sequence,
                "amount_cents": row.amount_cents,
                "due_on": row.due_on.isoformat(),
                "issued_on": row.issued_on.isoformat(),
                "days_early": row.days_early,
            }
            for row in report.rows
        ],
        view_render.instalment_due_before_issue_csv(report)
        if args.csv
        else view_render.instalment_due_before_issue_text(report),
    )
    return 0
