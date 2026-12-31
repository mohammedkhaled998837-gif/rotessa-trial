"""Carer documents running out, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing
from rotessa.cli.render.collection import csv_text
from rotessa.domain.credential_expiry import CredentialExpiry
from rotessa.domain.credentials import label


def credential_expiry_text(report: CredentialExpiry) -> str:
    """The months of the window and what runs out in each."""
    body = listing(
        report.months,
        "No document runs out in the window.",
        ["Month", "Documents", "Carers", "Most of them"],
        lambda month: [
            month.month_start.isoformat()[:7],
            str(month.documents),
            str(month.carers),
            "-" if month.worst_kind is None else label(month.worst_kind),
        ],
    )
    return f"{body}\n  {report.documents} documents run out across the window"


def credential_expiry_csv(report: CredentialExpiry) -> str:
    """The same months as a file, one row per kind."""
    rows: list[list[str]] = []
    for month in report.months:
        if not month.kinds:
            rows.append([month.month_start.isoformat()[:7], "", "0", "0"])
            continue
        for kind, count in month.kinds:
            rows.append([month.month_start.isoformat()[:7], kind, str(count), str(month.carers)])
    return csv_text(["month", "kind", "documents", "carers"], rows)
