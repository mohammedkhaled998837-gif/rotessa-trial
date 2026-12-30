"""Typed failures with stable machine codes.

Every failure the tool reports carries a stable ``code``, a sentence for a
person, and the process exit status that code implies. Integrations branch on
the code; wording is free to change without breaking them.

Exit status contract, the same for every command:

    0  the request was answered in full
    1  a usable request produced a negative or partial answer
    2  the request could not be used at all: bad input, unknown reference,
       broken environment, or a rule that forbids the operation
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from enum import IntEnum
from types import MappingProxyType
from typing import Any, ClassVar, NoReturn


class ExitStatus(IntEnum):
    """Process exit statuses the CLI promises to callers."""

    OK = 0
    NEGATIVE = 1
    UNUSABLE = 2


@dataclass(frozen=True, slots=True)
class ErrorReport:
    """The serialisable shape of a failure, used for ``--json`` output."""

    code: str
    message: str
    exit_status: int
    hint: str | None = None
    context: Mapping[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "error": {
                "code": self.code,
                "message": self.message,
                "exit_status": self.exit_status,
            }
        }
        if self.hint is not None:
            payload["error"]["hint"] = self.hint
        if self.context:
            payload["error"]["context"] = dict(self.context)
        return payload


class RotessaError(Exception):
    """Base class for every failure the tool raises on purpose.

    Subclasses set ``code`` and ``exit_status`` as class attributes so a
    handler can decide what to do without parsing the message.
    """

    code: ClassVar[str] = "internal.unexpected"
    exit_status: ClassVar[ExitStatus] = ExitStatus.UNUSABLE

    def __init__(
        self,
        message: str,
        *,
        hint: str | None = None,
        context: Mapping[str, Any] | None = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.hint = hint
        self._context = MappingProxyType(dict(context or {}))

    @property
    def context(self) -> Mapping[str, Any]:
        return self._context

    def to_report(self) -> ErrorReport:
        return ErrorReport(
            code=self.code,
            message=self.message,
            exit_status=int(self.exit_status),
            hint=self.hint,
            context=self._context,
        )

    def __str__(self) -> str:
        return f"{self.code}: {self.message}"


class InputError(RotessaError):
    """The caller's value is malformed: wrong type, range, or format."""

    code = "input.invalid"


class NotFoundError(RotessaError):
    """A referenced record does not exist."""

    code = "lookup.not_found"


class DuplicateError(RotessaError):
    """A record with the same natural key already exists."""

    code = "lookup.duplicate"


class ConflictError(RotessaError):
    """The requested change contradicts the current state of another record."""

    code = "state.conflict"


class TransitionError(RotessaError):
    """The requested state change is not allowed from the current state."""

    code = "state.transition_forbidden"


class RuleError(RotessaError):
    """A domain rule forbids the operation, even though the input is well formed."""

    code = "rule.violated"


class LimitError(RotessaError):
    """A configured ceiling would be exceeded by this operation."""

    code = "limit.exceeded"


def refuse(
    field: str,
    text: str,
    message: str,
    *,
    hint: str | None = None,
    cause: BaseException | None = None,
) -> NoReturn:
    """Refuse a value, naming the field and echoing what was given.

    Every parse failure in the tool reports the same two context keys, so a
    caller can point at the offending field without reading the sentence. That
    shape lives here once rather than in each parser.
    """
    raise InputError(message, hint=hint, context={"field": field, "value": text}) from cause


class StorageError(RotessaError):
    """The database or a file on disk could not be read or written."""

    code = "storage.failure"


class ConfigError(RotessaError):
    """Configuration is missing or unusable."""

    code = "config.invalid"


class RuntimeEnvironmentError(RotessaError):
    """The runtime environment cannot support the command."""

    code = "environment.unsupported"


class NegativeAnswerError(RotessaError):
    """The request was valid and the honest answer is negative.

    This exists so that commands with a real "no" (an item is not available,
    an invoice is not overdue) exit 1 with a code instead of pretending the
    answer was a success or an error.
    """

    code = "answer.negative"
    exit_status = ExitStatus.NEGATIVE


ERROR_TYPES: tuple[type[RotessaError], ...] = (
    InputError,
    NotFoundError,
    DuplicateError,
    ConflictError,
    TransitionError,
    RuleError,
    LimitError,
    StorageError,
    ConfigError,
    RuntimeEnvironmentError,
    NegativeAnswerError,
)

_CODE_OWNERS: dict[str, type[RotessaError]] = {cls.code: cls for cls in ERROR_TYPES}
_CODE_OWNERS[RotessaError.code] = RotessaError


def error_for_code(code: str) -> type[RotessaError]:
    """Look up the class that owns ``code``.

    Raises :class:`KeyError` for an unregistered code: a code that no class
    owns would be a silently unhandled failure, which is worse than a crash.
    """
    return _CODE_OWNERS[code]


def known_codes() -> tuple[str, ...]:
    """Every registered error code, sorted, for documentation tests."""
    return tuple(sorted(_CODE_OWNERS))
