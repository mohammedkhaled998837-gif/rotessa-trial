"""The handler for the visits that were called off."""

from __future__ import annotations

import argparse

from rotessa.cli.context import CliContext
from rotessa.cli.render import cancellations as view_render
from rotessa.domain import cancellations as cancellation_rules


def handle_cancellations(ctx: CliContext, args: argparse.Namespace) -> int:
    rows = cancellation_rules.cancellations(ctx.database, start=args.start, end=args.end)
    if args.by_reason:
        reasons = cancellation_rules.summarise(rows).reasons
        ctx.emit(
            [
                {"reason": reason.reason, "visits": reason.visits, "minutes": reason.minutes}
                for reason in reasons
            ],
            view_render.reasons_csv(reasons) if args.csv else view_render.reasons_text(reasons),
        )
        return 0
    if args.by_client:
        clients = cancellation_rules.by_client(rows)
        ctx.emit(
            [
                {"client": row.client_reference, "visits": row.visits, "minutes": row.minutes}
                for row in clients
            ],
            view_render.by_client_csv(clients) if args.csv else view_render.by_client_text(clients),
        )
        return 0
    summary = cancellation_rules.summarise(rows)
    ctx.emit(
        {
            "visits": summary.visits,
            "minutes": summary.minutes,
            "average_minutes": summary.average_minutes,
            "reasons": [
                {"reason": reason.reason, "visits": reason.visits, "minutes": reason.minutes}
                for reason in summary.reasons
            ],
            "cancellations": [
                {
                    "client": row.client_reference,
                    "date": row.visit_date.isoformat(),
                    "minutes": row.minutes,
                    "reason": row.reason,
                }
                for row in rows
            ],
        },
        view_render.cancellations_csv(rows)
        if args.csv
        else view_render.cancellations_text(rows, summary),
    )
    return 0
