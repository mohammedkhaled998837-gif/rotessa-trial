"""The error reporter works against the SDK version the extra resolves to.

``sentry-sdk`` is optional, so nothing in the suite installs it and nothing
notices when the function it calls is renamed. These tests stand in for three
versions of the module: one with the old scope opener, one with the newer name,
and one that only offers the reporting call itself.
"""

from __future__ import annotations

import sys
import types
from pathlib import Path
from typing import Any
from unittest.mock import Mock

import pytest

from rotessa import observability


class Scope:
    """The scope object the SDK hands to a context manager."""

    def __init__(self) -> None:
        self.extras: dict[str, Any] = {}

    def set_extra(self, key: str, value: Any) -> None:
        self.extras[key] = value

    def __enter__(self) -> Scope:
        return self

    def __exit__(self, *_: object) -> None:
        return None


def fake_sdk(openers: tuple[str, ...], *, captures: list[BaseException]) -> types.ModuleType:
    """A module that looks like the SDK, exposing only the names given."""
    module = types.ModuleType("sentry_sdk")
    module.init = lambda **_: None  # type: ignore[attr-defined]
    module.capture_exception = captures.append  # type: ignore[attr-defined]
    for name in openers:
        setattr(module, name, Scope)
    return module


@pytest.fixture
def dsn(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ROTESSA_SENTRY_DSN", "https://example.invalid/1")


def test_reporter_reads_the_documented_dsn(monkeypatch: pytest.MonkeyPatch) -> None:
    example = Path(__file__).resolve().parents[1] / ".env.example"
    (name,) = [
        line.partition("=")[0]
        for line in example.read_text(encoding="utf-8").splitlines()
        if "_SENTRY_DSN=" in line and not line.startswith("#")
    ]
    endpoint = "https://example.invalid/42"
    monkeypatch.setenv(name, endpoint)
    sdk = fake_sdk((), captures=[])
    initialise = Mock()
    monkeypatch.setattr(sdk, "init", initialise)
    monkeypatch.setitem(sys.modules, "sentry_sdk", sdk)

    assert observability.sentry_dsn() == endpoint
    assert observability.report_error(ValueError("boom")) is True
    initialise.assert_called_once_with(dsn=endpoint, traces_sample_rate=0.0)


@pytest.mark.parametrize("opener", observability.SCOPE_OPENERS)
def test_the_error_is_reported_whichever_scope_opener_exists(
    opener: str, dsn: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    captures: list[BaseException] = []
    monkeypatch.setitem(sys.modules, "sentry_sdk", fake_sdk((opener,), captures=captures))
    failure = ValueError("boom")

    assert observability.report_error(failure) is True
    assert captures == [failure]


def test_a_version_without_a_scope_opener_still_reports(
    dsn: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    captures: list[BaseException] = []
    monkeypatch.setitem(sys.modules, "sentry_sdk", fake_sdk((), captures=captures))
    failure = ValueError("boom")

    assert observability.report_error(failure, context={"route": "invoice"}) is True
    assert captures == [failure]


def test_no_configured_endpoint_reports_nothing(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("ROTESSA_SENTRY_DSN", raising=False)

    assert observability.report_error(ValueError("boom")) is False


def test_a_missing_extra_reports_nothing(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ROTESSA_SENTRY_DSN", "https://example.invalid/1")
    monkeypatch.setitem(sys.modules, "sentry_sdk", None)

    assert observability.report_error(ValueError("boom")) is False
