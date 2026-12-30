"""Structured logging and optional error reporting.

Logs are events, not sentences: each line is one JSON object with a stable
event name and named fields, so a log shipper can group by ``event`` and a
human can still read it. Nothing is written unless the operator asked for it,
because a CLI that chatters on stderr is a CLI people stop scripting.

Error reporting is opt-in through ``HIRVEL_SENTRY_DSN``. Without the extra
installed, or without a DSN, the reporter is a no-op that still records the
failure locally, which is the behaviour a self-hosted tool should have.
"""

from __future__ import annotations

import os
import sys
from contextlib import nullcontext
from typing import Any

import structlog

_LEVELS = {"quiet": 40, "info": 20, "debug": 10}
_configured = False


def configure_logging(level: str) -> None:
    """Set up structlog once, writing JSON lines to stderr."""
    global _configured
    if _configured:
        structlog.configure(
            wrapper_class=structlog.make_filtering_bound_logger(_LEVELS[level]),
        )
        return
    structlog.configure(
        processors=[
            structlog.contextvars.merge_contextvars,
            structlog.processors.add_log_level,
            structlog.processors.TimeStamper(fmt="iso", utc=True),
            structlog.processors.JSONRenderer(),
        ],
        wrapper_class=structlog.make_filtering_bound_logger(_LEVELS[level]),
        logger_factory=structlog.PrintLoggerFactory(file=sys.stderr),
        cache_logger_on_first_use=True,
    )
    _configured = True


def log_event(event: str, **fields: Any) -> None:
    """Record one structured event."""
    structlog.get_logger("rotessa").info(event, **fields)


def sentry_dsn() -> str | None:
    """The configured error-reporting endpoint, if any."""
    dsn = os.environ.get("HIRVEL_SENTRY_DSN", "").strip()
    return dsn or None


#: The names the SDK has given its scope opener, newest first. ``push_scope`` is
#: what the extra was written against; ``new_scope`` and ``isolation_scope`` are
#: what the newer majors ship, and the old name is gone from them.
SCOPE_OPENERS = ("isolation_scope", "new_scope", "push_scope")


def _scope(sdk: Any) -> Any:
    """A scope to attach context to, whichever SDK version is installed.

    An optional extra resolves to whatever version is current, so assuming one
    function exists means the reporter raises inside the handler that was
    supposed to report. The newest opener that exists wins, and a version with
    none of them still reports the error without context.
    """
    for name in SCOPE_OPENERS:
        opener = getattr(sdk, name, None)
        if opener is not None:
            return opener()
    return nullcontext()


def _attach(scope: Any, context: dict[str, Any]) -> None:
    """Put the caller's fields on the scope, where the SDK keeps them."""
    setter = getattr(scope, "set_extra", None)
    if setter is None:  # pragma: no cover - every version so far has it
        return
    for key, value in context.items():
        setter(key, value)


def report_error(error: BaseException, *, context: dict[str, Any] | None = None) -> bool:
    """Send a failure to the error tracker when one is configured.

    Returns whether the report was handed off, so a caller can decide to fall
    back to logging without guessing.
    """
    dsn = sentry_dsn()
    if dsn is None:
        return False
    try:
        import sentry_sdk
    except ImportError:
        log_event("sentry_unavailable", reason="sentry-sdk is not installed")
        return False
    sentry_sdk.init(dsn=dsn, traces_sample_rate=0.0)
    with _scope(sentry_sdk) as scope:
        _attach(scope, context or {})
        sentry_sdk.capture_exception(error)
    return True


def metrics_snapshot(database: object) -> dict[str, int]:
    """Counters a monitoring system can scrape from the health endpoint."""
    from rotessa.store.database import Database

    if not isinstance(database, Database):
        raise TypeError("metrics need a Database")
    return {
        "customers": database.scalar_int("SELECT count(*) FROM customers"),
        "units": database.scalar_int("SELECT count(*) FROM units"),
        "open_agreements": database.scalar_int(
            "SELECT count(*) FROM agreements WHERE state IN ('draft', 'reserved', 'on_hire')"
        ),
        "unpaid_invoices": database.scalar_int(
            "SELECT count(*) FROM invoices WHERE status IN ('issued', 'part_paid')"
        ),
    }
