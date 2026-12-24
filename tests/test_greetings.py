"""Tests for the public greeting functions."""

import pytest

from arma3_query_modpack import hello


def test_hello_default(patched_username: str) -> None:
    """Calling hello without arguments uses "python-template" as the default."""
    assert hello() == f"Hello, {patched_username}!"


def test_hello_name() -> None:
    """Calling hello with a name correctly formats the name in the greeting."""
    assert hello("world") == "Hello, world!"


def test_hello_incorrect_type() -> None:
    """Calling hello with a non-string raises TypeError."""
    with pytest.raises(TypeError, match=r"^Expected name of type str, got int$"):
        hello(123)  # ty: ignore[invalid-argument-type]
