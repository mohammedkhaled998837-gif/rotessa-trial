"""The handler for the courses with no provider."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import training_no_provider as view_render
from rotessa.domain import training_no_provider as provider_rules


def handle_training_no_provider(ctx: CliContext, args: argparse.Namespace) -> int:
    report = provider_rules.training_no_provider(ctx.database)
    common.emit_table(ctx, args, view_render.training_no_provider_table(report))
    return 0


register = common.report(
    "training-no-provider",
    "which courses name no provider",
    handle_training_no_provider,
)
