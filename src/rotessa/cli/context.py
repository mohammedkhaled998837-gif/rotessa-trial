"""Everything a command needs that is not its own arguments.

The context is built once, before dispatch, so every command opens the same
database with the same clock and reports through the same channel.
"""

from __future__ import annotations

import json
import os
import sys
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, TextIO

from rotessa.clock import Clock, FrozenClock, SystemClock
from rotessa.errors import ConfigError
from rotessa.store.database import Database

DEFAULT_DB_NAME = "rotessa.db"


def default_database_path() -> Path:
    """Where the database lives when nothing says otherwise."""
    override = os.environ.get("ROTESSA_DB")
    if override:
        return Path(override).expanduser()
    base = os.environ.get("XDG_DATA_HOME")
    root = Path(base).expanduser() if base else Path.home() / ".local" / "share"
    return root / "rotessa" / DEFAULT_DB_NAME


def actor_from(explicit: str | None) -> str | None:
    """The actor for a change: the flag, else the environment, else nothing."""
    candidate = explicit or os.environ.get("ROTESSA_ACTOR", "")
    return candidate.strip() or None


@dataclass
class CliContext:
    """The parsed global options, plus the output channel."""

    database: Database
    clock: Clock
    actor: str | None
    json_mode: bool
    stdout: TextIO
    report_heading: str = ""

    def emit(self, payload: Any, text: str) -> None:
        """Write the machine form or the human form, never both."""
        if self.json_mode:
            json.dump(payload, self.stdout, indent=2, sort_keys=True, default=str)
            self.stdout.write("\n")
        elif text:
            if self.report_heading:
                self.stdout.write(self.report_heading + "\n")
            self.stdout.write(text.rstrip("\n") + "\n")

    def require_actor(self) -> str:
        if self.actor is None:
            raise ConfigError(
                "no actor was given for this change",
                hint="pass --actor <name>, or set ROTESSA_ACTOR",
                context={"flag": "--actor"},
            )
        return self.actor


def build_clock() -> Clock:
    """The clock the run uses: the real one, or the instant ``ROTESSA_NOW`` names.

    A replayed run and a demonstration both need to say what day it is, and a test
    that depends on the wall clock is a test that fails at midnight. ``ROTESSA_NOW``
    is read here and nowhere else.
    """
    fixed = os.environ.get("ROTESSA_NOW", "").strip()
    if not fixed:
        return SystemClock()
    try:
        instant = datetime.fromisoformat(fixed.replace("Z", "+00:00"))
        offset = instant.utcoffset()
        return FrozenClock(instant, timezone(offset) if offset is not None else timezone.utc)
    except ValueError as exc:
        raise ConfigError(
            "ROTESSA_NOW is not an instant",
            hint="use an ISO instant such as 2026-03-02T09:30:00+00:00",
            context={"value": fixed},
        ) from exc


def open_database(path: Path, *, create_directory: bool) -> Database:
    """Open the database, creating its directory when the caller allows it."""
    if create_directory and not path.parent.exists():
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
        except OSError as exc:
            raise ConfigError(
                f"cannot create the database directory {path.parent}",
                context={"path": str(path), "reason": str(exc)},
            ) from exc
    return Database.open(path)


def stderr() -> TextIO:
    return sys.stderr
