"""The handler for carer documents that lapsed before they were issued."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import credential_expires_before_issue as view_render
from rotessa.domain import credential_expires_before_issue as lapse_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the credential expires before issue report."""
    parser = common.add_window(
        actions,
        "credential-expires-before-issue",
        "which carer documents run out before they were issued",
        handle_credential_expires_before_issue,
    )
    common.add_csv(parser)


def handle_credential_expires_before_issue(ctx: CliContext, args: argparse.Namespace) -> int:
    report = lapse_rules.credential_expires_before_issue(
        ctx.database, start=args.start, end=args.end
    )
    ctx.emit(
        [
            {
                "credential_id": row.credential_id,
                "carer_reference": row.carer_reference,
                "kind": row.kind,
                "issued_on": row.issued_on.isoformat(),
                "expires_on": row.expires_on.isoformat(),
                "days_short": row.days_short,
            }
            for row in report.rows
        ],
        view_render.credential_expires_before_issue_csv(report)
        if args.csv
        else view_render.credential_expires_before_issue_text(report),
    )
    return 0
