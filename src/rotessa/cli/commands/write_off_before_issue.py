"""The handler for write-offs recorded before their invoice."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import write_off_before_issue as view_render
from rotessa.domain import write_off_before_issue as write_off_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the write off before issue report."""
    parser = common.add_window(
        actions,
        "write-off-before-issue",
        "which write-offs were recorded before their invoice was issued",
        handle_write_off_before_issue,
    )
    common.add_csv(parser)


def handle_write_off_before_issue(ctx: CliContext, args: argparse.Namespace) -> int:
    report = write_off_rules.write_off_before_issue(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "write_off_id": row.write_off_id,
                "number": row.number,
                "funder_reference": row.funder_reference,
                "amount_cents": row.amount_cents,
                "written_off_on": row.written_off_on.isoformat(),
                "issued_on": row.issued_on.isoformat(),
                "days_early": row.days_early,
            }
            for row in report.rows
        ],
        view_render.write_off_before_issue_csv(report)
        if args.csv
        else view_render.write_off_before_issue_text(report),
    )
    return 0
