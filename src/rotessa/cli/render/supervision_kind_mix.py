"""What the month's supervisions were, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing
from rotessa.cli.render.collection import csv_text
from rotessa.domain.supervision_kind_mix import SupervisionKindMix


def _share(value: float | None) -> str:
    """A share of the month's supervisions, or a dash for a quiet month."""
    return "-" if value is None else f"{value:.0%}"


def supervision_kind_mix_text(report: SupervisionKindMix) -> str:
    """The months of the window and what each held."""
    body = listing(
        report.months,
        "No supervision was held in the window.",
        ["Month", "Held", "One to ones", "Other", "Carers", "One to one share"],
        lambda month: [
            month.month_start.isoformat()[:7],
            str(month.supervisions),
            str(month.one_to_one),
            str(month.supervisions - month.one_to_one),
            str(month.carers),
            _share(month.one_to_one_share),
        ],
    )
    return f"{body}\n  {report.one_to_one} one to ones across the window"


def supervision_kind_mix_csv(report: SupervisionKindMix) -> str:
    """The same months as a file."""
    return csv_text(
        ["month", "supervisions", "one_to_one", "other", "carers", "one_to_one_share"],
        [
            [
                month.month_start.isoformat()[:7],
                str(month.supervisions),
                str(month.one_to_one),
                str(month.supervisions - month.one_to_one),
                str(month.carers),
                "" if month.one_to_one_share is None else f"{month.one_to_one_share:.3f}",
            ]
            for month in report.months
        ],
    )
