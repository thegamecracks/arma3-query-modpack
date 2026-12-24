"""A set of functions to return greetings."""

import getpass

__all__ = ("hello",)


def hello(name: str | None = None) -> str:
    """Create a greeting message.

    :param name: The name to be greeted. If none, uses the current username.
    :returns: The formatted greeting.
    """
    if name is None:
        name = getpass.getuser()

    return _create_hello_greeting(name)


def _create_hello_greeting(name: str) -> str:
    # Internal functions don't need docstrings
    if not isinstance(name, str):
        raise TypeError(f"Expected name of type str, got {type(name).__name__}")  # noqa: TRY003

    return f"Hello, {name}!"
