"""One folder a manager can hand to an inspector.

An inspection is not a conversation about the tool; it is a request for the
record of a period in a form somebody else can open. Everything in the pack is
already computed somewhere in the tool: the cover report knows what was
scheduled and what happened, the medication record knows which doses were
answered, the incident register knows what went wrong, and the clearance
register knows whose paperwork had run out. This module puts those pages in one
directory, in a format a spreadsheet opens without an argument.

Two decisions are worth stating. The pack is written once and never appended
to, so a file in it cannot disagree with the manifest beside it: the manifest
carries a SHA-256 for every file, and a pack whose bytes changed is detectable.
And nothing is overwritten by accident: an existing directory is refused unless
the caller says otherwise.
"""

from __future__ import annotations

import csv
import hashlib
import io
import json
from datetime import date
from pathlib import Path

from rotessa import __version__
from rotessa.errors import InputError
from rotessa.pack import pages
from rotessa.pack.base import PackFile
from rotessa.store.database import Database
from rotessa.store.migrations import MIGRATIONS

MANIFEST_NAME = "manifest.json"

__all__ = ["MANIFEST_NAME", "PackFile", "as_csv", "build", "write"]


def build(database: Database, *, start: date, end: date) -> tuple[PackFile, ...]:
    """Every page of the pack for one period, in the order it is handed over."""
    if end < start:
        raise InputError(
            "the pack period ends before it starts",
            context={"start": start.isoformat(), "end": end.isoformat()},
        )
    return (
        pages.compliance(database, start, end),
        pages.clients(database),
        pages.cover(database, start, end),
        pages.missed(database, start, end),
        pages.medication(database, start, end),
        pages.incidents(database, start, end),
        pages.incident_actions(database, start, end),
        pages.notes(database, start, end),
        pages.risks(database, start, end),
        pages.pauses(database, start, end),
        pages.complaints(database, start, end),
        pages.pay_lines(database, start, end),
        pages.reminders(database, start, end),
        pages.clearances(database, end),
        pages.absences(database, start, end),
        pages.trainings(database, start, end),
        pages.medicine_returns(database, start, end),
        pages.supervisions(database, start, end),
    )


def as_csv(pack_file: PackFile) -> str:
    """The file as CSV, quoted only where a value needs it."""
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\n")
    for row in pack_file.rows:
        writer.writerow(row)
    return buffer.getvalue()


def _manifest(files: list[tuple[PackFile, bytes]], *, start: date, end: date) -> bytes:
    document = {
        "tool": "rotessa",
        "version": __version__,
        "schema_version": MIGRATIONS[-1].version,
        "period_start": start.isoformat(),
        "period_end": end.isoformat(),
        "files": [
            {
                "name": pack_file.name,
                "rows": pack_file.data_rows,
                "bytes": len(payload),
                "sha256": hashlib.sha256(payload).hexdigest(),
            }
            for pack_file, payload in files
        ],
    }
    return (json.dumps(document, indent=2, sort_keys=True) + "\n").encode("utf-8")


def write(
    pack_files: tuple[PackFile, ...],
    directory: Path,
    *,
    start: date,
    end: date,
    force: bool = False,
) -> Path:
    """Write the pack into a directory and return the manifest path.

    An existing directory is only written into when the caller asked for it:
    an inspection pack that quietly replaced last month's would be worse than
    one that refused.
    """
    if directory.exists():
        if not directory.is_dir():
            raise InputError(
                "the pack destination is a file, not a directory",
                context={"path": str(directory)},
            )
        if any(directory.iterdir()) and not force:
            raise InputError(
                "the pack directory is not empty",
                hint="pick an empty directory, or pass --force to replace the files in it",
                context={"path": str(directory)},
            )
    directory.mkdir(parents=True, exist_ok=True)
    written: list[tuple[PackFile, bytes]] = []
    for pack_file in pack_files:
        payload = as_csv(pack_file).encode("utf-8")
        (directory / pack_file.name).write_bytes(payload)
        written.append((pack_file, payload))
    manifest = directory / MANIFEST_NAME
    manifest.write_bytes(_manifest(written, start=start, end=end))
    return manifest
