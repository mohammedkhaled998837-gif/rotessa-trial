"""The handler for contracts whose notice period ends in a window."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import notice as notice_render
from rotessa.domain import notice as notice_rules


def handle_contracts_ending(ctx: CliContext, args: argparse.Namespace) -> int:
    rows = notice_rules.ending_contracts(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "funder_reference": row.funder_reference,
                "funder_name": row.funder_name,
                "served_on": row.served_on.isoformat(),
                "notice_days": row.notice_days,
                "ends_on": row.ends_on.isoformat(),
                "clients": row.clients,
                "visits_after": row.visits_after,
            }
            for row in rows
        ],
        notice_render.ending_text(rows),
    )
    return 0


register = common.report(
    "contracts-ending",
    "which contracts end in a window, and what is still booked after they do",
    handle_contracts_ending,
    dates="window",
)
