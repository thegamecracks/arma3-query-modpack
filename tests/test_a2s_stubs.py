"""Tests for the offline AsyncA2S stub and fixture factory."""

import asyncio

import pytest
from little_a2s import ClientEventInfo, ClientEventRules

from tests.fixtures.a2s_stubs import (
    StubA2S,
    client_factory,
    load_info,
    load_rules,
)


@pytest.mark.parametrize(
    ("host", "port", "slug"),
    [
        ("arma.thegamecracks.xyz", 2303, "arma"),
        ("wh.thegamecracks.xyz", 2307, "wh"),
        ("ia1.420thdelta.net", 2303, "ia1"),
    ],
)
def test_client_factory_routes_addresses(host: str, port: int, slug: str) -> None:
    """The factory returns a client backed by the matching fixture."""
    client = client_factory(host, port)
    assert isinstance(client, StubA2S)
    assert client.slug == slug


def test_stub_returns_fixture_responses() -> None:
    """The stub async context manager returns canned fixture info and rules."""
    host, port, slug = "wh.thegamecracks.xyz", 2307, "wh"

    async def query() -> None:
        async with client_factory(host, port) as client:
            info = await client.info()
            rules = await client.rules()

        assert isinstance(info, ClientEventInfo)
        assert isinstance(rules, ClientEventRules)
        assert info == load_info(slug)
        assert rules == load_rules(slug)

    asyncio.run(query())


def test_client_factory_unknown_address() -> None:
    """The factory raises for addresses without a committed fixture."""
    with pytest.raises(
        LookupError,
        match=r"^Unknown A2S server: example\.com:27015$",
    ):
        client_factory("example.com", 27015)
