"""Identifiers that sort in creation order.

Every record gets an opaque id made of a short entity prefix plus a ULID.
The prefix makes a log line or an audit row readable without a join, and the
ULID's leading timestamp means a plain ``ORDER BY id`` returns records in the
order they were created, even across processes.

Ids are data, not keys the caller may guess: the random half is 80 bits.
"""

from __future__ import annotations

import re
import secrets
from collections.abc import Callable
from datetime import datetime, timezone

from rotessa.errors import InputError

CROCKFORD_ALPHABET = "0123456789ABCDEFGHJKMNPQRSTVWXYZ"
ULID_LENGTH = 26
_PREFIX_PATTERN = re.compile(r"^[a-z][a-z0-9]{1,15}$")
_RANDOM_BYTES = 10


def _encode(value: int, length: int) -> str:
    digits = []
    for _ in range(length):
        value, remainder = divmod(value, 32)
        digits.append(CROCKFORD_ALPHABET[remainder])
    return "".join(reversed(digits))


def new_ulid(instant: datetime, *, entropy: bytes | None = None) -> str:
    """Build a ULID for ``instant`` (timezone-aware, any offset)."""
    if instant.tzinfo is None:
        raise InputError(
            "a ULID needs an aware instant",
            hint="pass a datetime with tzinfo set",
        )
    milliseconds = int(instant.astimezone(timezone.utc).timestamp() * 1000)
    if not 0 <= milliseconds < 2**48:
        raise InputError(
            "instant is outside the ULID range",
            context={"instant": instant.isoformat()},
        )
    raw = secrets.token_bytes(_RANDOM_BYTES) if entropy is None else entropy
    if len(raw) != _RANDOM_BYTES:
        raise InputError(
            "ULID entropy must be exactly 10 bytes",
            context={"length": str(len(raw))},
        )
    return _encode(milliseconds, 10) + _encode(int.from_bytes(raw, "big"), 16)


def new_id(
    prefix: str,
    *,
    instant: datetime,
    entropy: Callable[[int], bytes] | None = None,
) -> str:
    """A prefixed, sortable identifier: ``cli_01JQ8Z...``.

    ``entropy`` is injected so a test can pin the random half; production
    callers leave it alone and get ``secrets``.
    """
    if _PREFIX_PATTERN.match(prefix) is None:
        raise InputError(
            f"identifier prefix {prefix!r} is not usable",
            hint="use lowercase letters and digits, starting with a letter",
            context={"prefix": prefix},
        )
    raw = entropy(_RANDOM_BYTES) if entropy is not None else None
    return f"{prefix}_{new_ulid(instant, entropy=raw)}"


def id_instant(identifier: str) -> datetime:
    """Recover the creation instant from an identifier, for diagnostics."""
    _, _, ulid = identifier.rpartition("_")
    if len(ulid) != ULID_LENGTH:
        raise InputError(
            "identifier is not in the Rotessa format",
            hint="expected <prefix>_<26-character ULID>",
            context={"value": identifier},
        )
    milliseconds = 0
    for character in ulid[:10]:
        index = CROCKFORD_ALPHABET.find(character)
        if index < 0:
            raise InputError(
                "identifier contains a character outside the ULID alphabet",
                context={"value": identifier},
            )
        milliseconds = milliseconds * 32 + index
    return datetime.fromtimestamp(milliseconds / 1000, tz=timezone.utc)
