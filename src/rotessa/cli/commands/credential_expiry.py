"""The handler for which carer documents run out by month."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import credential_expiry as view_render
from rotessa.domain import credential_expiry as expiry_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the credential expiry report."""
    parser = common.add_window(
        actions,
        "credential-expiry",
        "which carer documents run out in each month, and how many carers that leaves short",
        handle_credential_expiry,
    )
    common.add_csv(parser)


def handle_credential_expiry(ctx: CliContext, args: argparse.Namespace) -> int:
    report = expiry_rules.credential_expiry(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "month": month.month_start.isoformat()[:7],
                "documents": month.documents,
                "carers": month.carers,
                "kinds": [{"kind": kind, "documents": count} for kind, count in month.kinds],
            }
            for month in report.months
        ],
        view_render.credential_expiry_csv(report)
        if args.csv
        else view_render.credential_expiry_text(report),
    )
    return 0
