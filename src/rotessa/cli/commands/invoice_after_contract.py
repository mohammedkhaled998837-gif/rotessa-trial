"""The handler for invoices that bill past the end of their contract."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import invoice_after_contract as view_render
from rotessa.domain import invoice_after_contract as after_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the invoice past a contract end report."""
    parser = common.add_window(
        actions,
        "invoice-after-contract",
        "invoices whose period runs past the day their contract ended",
        handle_invoice_after_contract,
    )
    common.add_csv(parser)


def handle_invoice_after_contract(ctx: CliContext, args: argparse.Namespace) -> int:
    report = after_rules.invoices_after_contract(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "invoice_id": row.invoice_id,
                "number": row.number,
                "funder_reference": row.funder_reference,
                "state": row.state,
                "period_start": row.period_start.isoformat(),
                "period_end": row.period_end.isoformat(),
                "ends_on": row.ends_on.isoformat(),
                "days_after": row.days_after,
                "wholly_unfunded": row.wholly_unfunded,
                "total_cents": row.total_cents,
            }
            for row in report.rows
        ],
        view_render.invoice_after_contract_csv(report)
        if args.csv
        else view_render.invoice_after_contract_text(report),
    )
    return 0
