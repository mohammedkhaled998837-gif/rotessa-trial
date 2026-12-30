"""Money arithmetic: parsing, rounding, and splits that must not lose a cent."""

from __future__ import annotations

import pytest
from hypothesis import given
from hypothesis import strategies as st

from rotessa.errors import InputError
from rotessa.money import (
    allocate,
    apply_rate_bp,
    format_cents,
    parse_cents,
    parse_rate_bp,
    round_half_away,
    scale,
)


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("0", 0),
        ("12", 1200),
        ("12.5", 1250),
        ("12.50", 1250),
        ("0.01", 1),
        ("1,234.56", 123456),
        ("-1,234.56", -123456),
        ("-0.05", -5),
        ("+7.25", 725),
        ("1.000", 100),
        (".5", 50),
    ],
)
def test_parse_cents_accepts_decimal_amounts(text: str, expected: int) -> None:
    assert parse_cents(text) == expected


@pytest.mark.parametrize(
    ("text", "fragment"),
    [
        ("", "empty"),
        ("12.345", "fraction of a cent"),
        ("1,23.00", "thousands separator"),
        ("12,34", "thousands separator"),
        ("$12", "not a decimal number"),
        ("twelve", "not a decimal number"),
    ],
)
def test_parse_cents_refuses_malformed_amounts(text: str, fragment: str) -> None:
    with pytest.raises(InputError) as caught:
        parse_cents(text)
    assert fragment in caught.value.message


def test_parse_cents_refuses_amounts_beyond_the_supported_range() -> None:
    with pytest.raises(InputError):
        parse_cents("99999999999999999999")


@pytest.mark.parametrize(
    ("text", "expected"),
    [("0", 0), ("8.25", 825), ("20", 2000), ("8.25%", 825), ("0.01", 1)],
)
def test_parse_rate_bp(text: str, expected: int) -> None:
    assert parse_rate_bp(text) == expected


@pytest.mark.parametrize("text", ["-1", "1000.01", "8.255", ""])
def test_parse_rate_bp_refuses_unusable_rates(text: str) -> None:
    with pytest.raises(InputError):
        parse_rate_bp(text)


@pytest.mark.parametrize(
    ("cents", "expected"),
    [(0, "0.00"), (5, "0.05"), (-5, "-0.05"), (123456, "1,234.56"), (-123456, "-1,234.56")],
)
def test_format_cents(cents: int, expected: str) -> None:
    assert format_cents(cents) == expected


def test_format_cents_can_omit_grouping() -> None:
    assert format_cents(123456, grouped=False) == "1234.56"


@pytest.mark.parametrize(
    ("numerator", "denominator", "expected"),
    [
        (1, 2, 1),
        (3, 2, 2),
        (-1, 2, -1),
        (-3, 2, -2),
        (1, 3, 0),
        (2, 3, 1),
        (0, 7, 0),
    ],
)
def test_round_half_away(numerator: int, denominator: int, expected: int) -> None:
    assert round_half_away(numerator, denominator) == expected


def test_round_half_away_refuses_a_non_positive_denominator() -> None:
    with pytest.raises(InputError):
        round_half_away(1, 0)


def test_apply_rate_bp_rounds_once() -> None:
    assert apply_rate_bp(1000, 825) == 83
    assert apply_rate_bp(999, 2000) == 200
    assert apply_rate_bp(-1000, 825) == -83


def test_scale_multiplies_by_whole_quantities() -> None:
    assert scale(2400, 5) == 12000


def test_scale_refuses_overflow() -> None:
    with pytest.raises(InputError):
        scale(10**14, 100)


def test_allocate_splits_without_losing_a_cent() -> None:
    parts = allocate(100, [1, 1, 1])
    assert sum(parts) == 100
    assert parts == [34, 33, 33]


def test_allocate_keeps_the_sign_for_credit_notes() -> None:
    parts = allocate(-100, [1, 1, 1])
    assert sum(parts) == -100
    assert parts == [-34, -33, -33]


def test_allocate_weights_zero_shares() -> None:
    assert allocate(10, [1, 0, 1]) == [5, 0, 5]


def test_allocate_refuses_unusable_weights() -> None:
    with pytest.raises(InputError):
        allocate(10, [])
    with pytest.raises(InputError):
        allocate(10, [0, 0])
    with pytest.raises(InputError):
        allocate(10, [1, -1])


def with_one_unit(values: list[int]) -> list[int]:
    """Give a list of weights something to divide, without rejecting a draw.

    A filter that only accepts a positive sum makes Hypothesis throw most of its
    inputs away, which on a busy machine trips its own "input generation is
    slow" health check: the test fails for the speed of the machine rather than
    for the arithmetic. One unit added to an all-zero draw keeps the case and
    costs nothing.
    """
    return values if sum(values) > 0 else [*values, 1]


@given(
    total=st.integers(min_value=-(10**9), max_value=10**9),
    weights=st.lists(st.integers(min_value=0, max_value=10**6), min_size=1, max_size=12).map(
        with_one_unit
    ),
)
def test_allocate_is_exact_and_proportional(total: int, weights: list[int]) -> None:
    parts = allocate(total, weights)
    assert sum(parts) == total
    total_weight = sum(weights)
    for part, weight in zip(parts, weights, strict=True):
        exact = abs(total) * weight / total_weight
        assert abs(abs(part) - exact) <= 1


@given(cents=st.integers(min_value=-(10**12), max_value=10**12))
def test_format_and_parse_round_trip(cents: int) -> None:
    assert parse_cents(format_cents(cents, grouped=False)) == cents
