"""Offline A2S client stubs backed by committed fixture captures."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Self

from little_a2s import (
    VAC,
    ClientEventInfo,
    ClientEventRules,
    Environment,
    ExtraInfo,
    Reader,
    ServerType,
    Visibility,
)

FIXTURES_DIR = Path(__file__).resolve().parent

ADDRESS_TO_SLUG: dict[tuple[str, int], str] = {
    ("arma.thegamecracks.xyz", 2303): "arma",
    ("wh.thegamecracks.xyz", 2307): "wh",
    ("ia1.420thdelta.net", 2303): "ia1",
}


def load_info(slug: str) -> ClientEventInfo:
    """Load a ClientEventInfo fixture for the given server slug."""
    data: dict[str, Any] = json.loads(
        (FIXTURES_DIR / slug / "info.json").read_text(encoding="utf-8"),
    )
    extra_data = data["extra"]
    extra = (
        ExtraInfo(
            port=extra_data.get("port"),
            steam_id=extra_data.get("steam_id"),
            spectator_port=extra_data.get("spectator_port"),
            spectator_name=extra_data.get("spectator_name"),
            keywords=extra_data.get("keywords"),
            game_id=extra_data.get("game_id"),
        )
        if extra_data is not None
        else None
    )
    return ClientEventInfo(
        protocol=data["protocol"],
        name=data["name"],
        map=data["map"],
        folder=data["folder"],
        game=data["game"],
        id=data["id"],
        players=data["players"],
        max_players=data["max_players"],
        bots=data["bots"],
        type=ServerType(data["type"]),
        environment=Environment(data["environment"]),
        visibility=Visibility(data["visibility"]),
        vac=VAC(data["vac"]),
        version=data["version"],
        extra=extra,
    )


def load_rules(slug: str) -> ClientEventRules:
    """Load a ClientEventRules fixture for the given server slug."""
    data = (FIXTURES_DIR / slug / "rules.bin").read_bytes()
    return ClientEventRules.from_reader(Reader(data))


class StubA2S:
    """An offline AsyncA2S stand-in returning canned fixture responses."""

    def __init__(self, slug: str) -> None:
        """Create a stub backed by the fixture for the given slug."""
        self.slug = slug

    async def __aenter__(self) -> Self:
        return self

    async def __aexit__(self, *_args: object) -> None:
        return None

    async def info(self) -> ClientEventInfo:
        """Return the fixture's A2S_INFO response."""
        return load_info(self.slug)

    async def rules(self) -> ClientEventRules:
        """Return the fixture's A2S_RULES response."""
        return load_rules(self.slug)


def client_factory(host: str, port: int) -> StubA2S:
    """Return a StubA2S for the fixture matching the given server address."""
    try:
        slug = ADDRESS_TO_SLUG[(host, port)]
    except KeyError:
        raise LookupError(f"Unknown A2S server: {host}:{port}") from None  # noqa: TRY003
    return StubA2S(slug)
