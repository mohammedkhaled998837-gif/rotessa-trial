"""Exact money arithmetic.

Rotessa never stores a float. Every amount is an integer number of USD cents,
and every operation that can lose a fraction says exactly how it rounds. That
is the whole point of this module: one place decides rounding, so an invoice
total and the sum of its lines cannot disagree by a cent.

Rounding rule: half away from zero, applied once, at the point where a
fraction is created (tax, a proportional split). Rates are basis points
(1 bp = 0.01%) so a tax rate of 8.25% is stored as ``825``.
"""

from __future__ import annotations

import re
from collections.abc import Sequence

from rotessa.errors import InputError, refuse

_MAX_ABS_CENTS = 10**15
_INTEGER_PART = re.compile(r"^-?\d+$")
_DECIMAL_PART = re.compile(r"^(-?)(\d*)(?:\.(\d+))?$")


def _check_range(cents: int, *, field: str) -> int:
    if abs(cents) > _MAX_ABS_CENTS:
        raise InputError(
            f"{field} is outside the supported range",
            hint=f"amounts must stay within +/- {_MAX_ABS_CENTS} cents",
            context={"field": field, "value": str(cents)},
        )
    return cents


def _hundredths(
    raw: str,
    *,
    field: str,
    text: str,
    not_number: str,
    too_precise: str,
    hint: str,
    negative_ok: bool,
) -> int:
    """A decimal as a whole number of hundredths, or a refusal.

    Money and percentages are both read the same way: a sign, a whole part and
    at most two decimal places. They differ only in what an over-precise value
    and a minus sign mean to them, so those three sentences are passed in and
    the arithmetic stays in one place.
    """
    match = _DECIMAL_PART.match(raw)
    if match is None:
        refuse(field, text, f"{field} is not a {not_number}")
    sign, whole, fraction = match.groups()
    fraction = fraction or ""
    if len(fraction) > 2 and fraction[2:].strip("0"):
        refuse(field, text, too_precise, hint=hint)
    value = int((whole or "0") + fraction[:2].ljust(2, "0"))
    if sign == "-":
        if not negative_ok:
            refuse(field, text, f"{field} must not be negative")
        return -value
    return value


def parse_cents(text: str, *, field: str = "amount") -> int:
    """Parse a decimal amount into whole cents.

    Accepts ``"12"``, ``"12.5"``, ``"12.50"``, ``"1,234.56"`` and a leading
    minus sign. Refuses anything that would need a fraction of a cent, a
    currency symbol, or a thousands separator in the wrong place.
    """
    raw = text.strip()
    if not raw:
        raise InputError(f"{field} is empty", context={"field": field})
    if raw.startswith("+"):
        raw = raw[1:]
    if "," in raw:
        head, _, tail = raw.rpartition(".")
        if not re.fullmatch(r"-?\d{1,3}(,\d{3})*", head or ""):
            refuse(
                field,
                text,
                f"{field} has a malformed thousands separator",
                hint="group digits in threes, as in 1,234.56",
            )
        raw = head.replace(",", "") + (f".{tail}" if tail else "")
    cents = _hundredths(
        raw,
        field=field,
        text=text,
        not_number="decimal number",
        too_precise=f"{field} has a fraction of a cent",
        hint="amounts are whole cents; 1.005 cannot be represented",
        negative_ok=True,
    )
    return _check_range(cents, field=field)


def parse_rate_bp(text: str, *, field: str = "rate") -> int:
    """Parse a percentage into basis points: ``"8.25"`` becomes ``825``."""
    raw = text.strip().rstrip("%").strip()
    if not raw:
        raise InputError(f"{field} is empty", context={"field": field})
    bp = _hundredths(
        raw,
        field=field,
        text=text,
        not_number="percentage",
        too_precise=f"{field} has more precision than a basis point",
        hint="percentages support two decimal places, as in 8.25",
        negative_ok=False,
    )
    if bp > 100_000:
        refuse(field, text, f"{field} is above 1000%")
    return bp


def is_integer_text(text: str) -> bool:
    """True when the text is a plain integer with no separators or decimals."""
    return _INTEGER_PART.match(text.strip()) is not None


def format_cents(cents: int, *, grouped: bool = True) -> str:
    """Render cents as a decimal string: ``-123456`` becomes ``-1,234.56``."""
    sign = "-" if cents < 0 else ""
    whole, fraction = divmod(abs(cents), 100)
    whole_text = f"{whole:,}" if grouped else str(whole)
    return f"{sign}{whole_text}.{fraction:02d}"


def round_half_away(numerator: int, denominator: int) -> int:
    """Integer division that rounds halves away from zero.

    ``numerator`` and ``denominator`` are integers; ``denominator`` must be
    positive. Used wherever a fraction is created so that every caller rounds
    the same way.
    """
    if denominator <= 0:
        raise InputError(
            "rounding denominator must be positive",
            context={"denominator": str(denominator)},
        )
    sign = -1 if numerator < 0 else 1
    magnitude = abs(numerator)
    quotient, remainder = divmod(magnitude, denominator)
    if remainder * 2 >= denominator:
        quotient += 1
    return sign * quotient


def apply_rate_bp(cents: int, basis_points: int) -> int:
    """Apply a basis-point rate to an amount, rounding once, half away from zero."""
    return round_half_away(cents * basis_points, 10_000)


def scale(cents: int, quantity: int) -> int:
    """Multiply an amount by a whole quantity, refusing overflow."""
    return _check_range(cents * quantity, field="amount")


def allocate(cents: int, weights: Sequence[int]) -> list[int]:
    """Split ``cents`` across ``weights`` so the parts sum back exactly.

    Each part is the proportional share floored to the cent; the remaining
    cents go one each to the largest fractional shares, ties broken by
    position, so the result is deterministic. Negative totals allocate by
    magnitude and keep the sign, which is what a credit note needs.
    """
    if not weights:
        raise InputError("cannot allocate across an empty weight list")
    if any(weight < 0 for weight in weights):
        raise InputError(
            "allocation weights must not be negative",
            context={"weights": ",".join(str(w) for w in weights)},
        )
    total_weight = sum(weights)
    if total_weight == 0:
        raise InputError("allocation weights must not all be zero")
    sign = -1 if cents < 0 else 1
    magnitude = abs(cents)
    shares: list[int] = []
    remainders: list[tuple[int, int]] = []
    for index, weight in enumerate(weights):
        numerator = magnitude * weight
        share, remainder = divmod(numerator, total_weight)
        shares.append(share)
        remainders.append((remainder, index))
    leftover = magnitude - sum(shares)
    remainders.sort(key=lambda pair: (-pair[0], pair[1]))
    for _, index in remainders[:leftover]:
        shares[index] += 1
    return [sign * share for share in shares]


#: A year of daily accrual: interest is quoted per annum and charged per day.
DAYS_IN_YEAR = 365


def daily_interest(cents: int, *, days: int, rate_bp: int) -> int:
    """Simple interest on an overdue amount, accrued daily and rounded once.

    Statutory and contractual interest is quoted per annum, so the daily figure
    is the annual rate over the days the money was late. The multiplication
    happens before the division and the fraction is rounded once, the way every
    other money figure in the tool is, so a hundred invoices do not each lose a
    cent to a different rounding moment.
    """
    _check_range(cents, field="amount")
    if days <= 0 or cents <= 0 or rate_bp <= 0:
        return 0
    return round_half_away(cents * rate_bp * days, 10_000 * DAYS_IN_YEAR)
