"""The handler for invoice lines that bill a paused client."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import invoice_line_over_pause as view_render
from rotessa.domain import invoice_line_over_pause as line_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the invoice line over pause report."""
    parser = common.add_window(
        actions,
        "invoice-line-over-pause",
        "which invoice lines bill a client whose care was paused",
        handle_invoice_line_over_pause,
    )
    common.add_csv(parser)


def handle_invoice_line_over_pause(ctx: CliContext, args: argparse.Namespace) -> int:
    report = line_rules.invoice_line_over_pause(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "line_id": row.line_id,
                "number": row.number,
                "funder_reference": row.funder_reference,
                "client_reference": row.client_reference,
                "minutes": row.minutes,
                "starts_on": row.starts_on.isoformat(),
                "ends_on": row.ends_on.isoformat(),
                "period_start": row.period_start.isoformat(),
                "period_end": row.period_end.isoformat(),
            }
            for row in report.rows
        ],
        view_render.invoice_line_over_pause_csv(report)
        if args.csv
        else view_render.invoice_line_over_pause_text(report),
    )
    return 0
