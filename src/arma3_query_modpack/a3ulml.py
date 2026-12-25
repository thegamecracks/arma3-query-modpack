"""Format Arma 3 Unix Launcher .a3ulml presets."""

from __future__ import annotations

import json
from collections.abc import Generator, Iterable
from dataclasses import asdict, dataclass

from .modpack import Mod, ModpackEntry


@dataclass(frozen=True, slots=True, kw_only=True)
class A3ulmlMod:
    """A mod entry in an Arma 3 Unix Launcher preset."""

    enabled: bool
    name: str
    path: str


@dataclass(frozen=True, slots=True, kw_only=True)
class A3ulmlPresetModel:
    """The top-level schema of an Arma 3 Unix Launcher preset."""

    mods: list[A3ulmlMod]


def _iter_mods(entries: Iterable[ModpackEntry]) -> Generator[A3ulmlMod]:
    for entry in entries:
        assert isinstance(entry, Mod)
        yield A3ulmlMod(
            enabled=True,
            name=entry.name,
            path=str(entry.steam_id),
        )


def format_a3ulml(entries: Iterable[ModpackEntry]) -> str:
    """Render an Arma 3 Unix Launcher preset for the given Modpack entries."""
    mods = sorted(_iter_mods(entries), key=lambda mod: mod.name.casefold())

    return json.dumps(asdict(A3ulmlPresetModel(mods=mods)), indent=4, ensure_ascii=False)
