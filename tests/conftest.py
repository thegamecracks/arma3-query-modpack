"""Shared fixtures for demonstrating conftest.py.

https://docs.pytest.org/en/stable/how-to/fixtures.html#scope-sharing-fixtures-across-classes-modules-packages-or-session

"""

import pytest


@pytest.fixture
def patched_username(monkeypatch: pytest.MonkeyPatch) -> str:
    """Monkeypatch the username returned by `getpass.getuser()`."""
    username = "testuser"
    monkeypatch.setattr("getpass.getuser", lambda: username)
    return username
