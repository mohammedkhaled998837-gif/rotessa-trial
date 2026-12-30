"""The handler for what the month's supervisions were."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import supervision_kind_mix as view_render
from rotessa.domain import supervision_kind_mix as kind_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the supervision kind report."""
    parser = common.add_window(
        actions,
        "supervision-kind-mix",
        "what each month's supervisions actually were, one to ones read apart from the rest",
        handle_supervision_kind_mix,
    )
    common.add_csv(parser)


def handle_supervision_kind_mix(ctx: CliContext, args: argparse.Namespace) -> int:
    report = kind_rules.supervision_kind_mix(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "month": month.month_start.isoformat()[:7],
                "supervisions": month.supervisions,
                "one_to_one": month.one_to_one,
                "carers": month.carers,
                "one_to_one_share": month.one_to_one_share,
            }
            for month in report.months
        ],
        view_render.supervision_kind_mix_csv(report)
        if args.csv
        else view_render.supervision_kind_mix_text(report),
    )
    return 0
