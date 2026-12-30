"""The handler for how long a period waits to be billed."""

from __future__ import annotations

import argparse

from rotessa.cli.context import CliContext
from rotessa.cli.render import invoice_lag as view_render
from rotessa.domain import invoice_lag as lag_rules


def handle_invoice_lag(ctx: CliContext, args: argparse.Namespace) -> int:
    lag = lag_rules.invoice_lag(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        {
            "average_days": lag.average_days,
            "slowest_days": lag.slowest_days,
            "drafts": lag.drafts,
            "funders": [
                {
                    "funder": funder.funder_reference,
                    "invoices": funder.invoices,
                    "average_days": funder.average_days,
                    "slowest_days": funder.slowest_days,
                }
                for funder in lag.funders
            ],
        },
        view_render.invoice_lag_csv(lag.funders) if args.csv else view_render.invoice_lag_text(lag),
    )
    return 0
