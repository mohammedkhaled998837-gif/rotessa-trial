"""The handler for the visits on a lapsed document."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import credential_on_duty as view_render
from rotessa.domain import credential_on_duty as duty_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the credential on duty report."""
    parser = common.add_window(
        actions,
        "credential-on-duty",
        "which visits were booked to a carer whose document had run out that day",
        handle_credential_on_duty,
    )
    common.add_csv(parser)


def handle_credential_on_duty(ctx: CliContext, args: argparse.Namespace) -> int:
    report = duty_rules.credential_on_duty(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "visit_id": row.visit_id,
                "carer_reference": row.carer_reference,
                "visit_date": row.visit_date.isoformat(),
                "kind": row.kind,
                "expired_on": row.expired_on.isoformat(),
            }
            for row in report.rows
        ],
        view_render.credential_on_duty_csv(report)
        if args.csv
        else view_render.credential_on_duty_text(report),
    )
    return 0
