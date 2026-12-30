"""Offline A2S client stubs backed by committed fixture captures.

Synthetic Arma 3 rule payloads must be escape-encoded before chunking because
little-a2s rejects unknown escape sequences.
"""

from __future__ import annotations

import json
from collections.abc import Sequence
from pathlib import Path
from types import TracebackType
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


def _escape_rules(data: bytes) -> bytes:
    """Escape Arma 3 rule bytes before splitting them into response chunks."""
    escaped = bytearray()
    for byte in data:
        if byte == 0x01:
            escaped.extend((0x01, 0x01))
        elif byte == 0x00:
            escaped.extend((0x01, 0x02))
        elif byte == 0xFF:
            escaped.extend((0x01, 0x03))
        else:
            escaped.append(byte)
    return bytes(escaped)


def _chunk_rules(escaped_payload: bytes) -> ClientEventRules:
    """Split an already-escaped Arma 3 rule payload into one-based chunks."""
    chunks = [escaped_payload[i : i + 125] for i in range(0, len(escaped_payload), 125)]
    total = len(chunks)

    return ClientEventRules(
        rules={bytes((index, total)): chunk for index, chunk in enumerate(chunks, start=1)},
    )


def rules_with_dlc_id(slug: str, steam_id: int) -> ClientEventRules:
    """Return fixture rules with one DLC Steam ID substituted."""
    base = load_rules(slug)
    payload = b"".join(base.rules.values())
    old_id = _escape_rules((1681170).to_bytes(3, "little"))
    if payload.count(old_id) != 1:
        msg = f"expected exactly one 3-byte DLC ID in {slug!r} fixture"
        raise LookupError(msg)

    new_id = _escape_rules(steam_id.to_bytes(3, "little"))
    return _chunk_rules(payload.replace(old_id, new_id))


def rules_with_entries(entries: Sequence[tuple[int, bool, str]]) -> ClientEventRules:
    """Build rules containing the given (steam_id, is_dlc, name) mod entries."""
    payload = bytearray(b"\x03\x00\x00\x00\x00\x00")
    payload.append(len(entries))

    for steam_id, dlc, name in entries:
        payload.extend((0).to_bytes(4, "little"))
        id_length = max(1, (steam_id.bit_length() + 7) // 8)
        payload.append(id_length | (0x10 if dlc else 0))
        payload.extend(steam_id.to_bytes(id_length, "little"))
        encoded_name = name.encode()
        payload.append(len(encoded_name))
        payload.extend(encoded_name)

    payload.append(0)
    return _chunk_rules(_escape_rules(bytes(payload)))


def rules_with_signatures(signatures: Sequence[str]) -> ClientEventRules:
    """Build rules containing the given server signature key names."""
    payload = bytearray(b"\x03\x00\x00\x00\x00\x00")
    payload.append(0)
    payload.append(len(signatures))

    for signature in signatures:
        encoded_signature = signature.encode()
        payload.append(len(encoded_signature))
        payload.extend(encoded_signature)

    return _chunk_rules(_escape_rules(bytes(payload)))


class StubA2S:
    """An offline AsyncA2S stand-in returning canned fixture responses."""

    def __init__(self, slug: str, *, rules: ClientEventRules | None = None) -> None:
        """Create a stub backed by the fixture for the given slug."""
        self.slug = slug
        self._rules = rules

    async def __aenter__(self) -> Self:
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc_val: BaseException | None,
        tb: TracebackType | None,
    ) -> None:
        return None

    async def info(self) -> ClientEventInfo:
        """Return the fixture's A2S_INFO response."""
        return load_info(self.slug)

    async def rules(self) -> ClientEventRules:
        """Return the fixture's A2S_RULES response."""
        if self._rules is not None:
            return self._rules
        return load_rules(self.slug)


def client_factory(host: str, port: int) -> StubA2S:
    """Return a StubA2S for the fixture matching the given server address."""
    try:
        slug = ADDRESS_TO_SLUG[(host, port)]
    except KeyError:
        raise LookupError(f"Unknown A2S server: {host}:{port}") from None  # noqa: TRY003

    return StubA2S(slug)
