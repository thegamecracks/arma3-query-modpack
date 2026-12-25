"""Format Arma 3 Unix Launcher .a3ulml presets."""

from __future__ import annotations

import json
from collections.abc import Generator, Iterable
from dataclasses import asdict, dataclass

from .modpack import CreatorDlc, Modpack, ModpackEntry
from .report import OmittedCreatorDlc, OmittedEntry, OmittedMod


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


@dataclass(frozen=True, slots=True, kw_only=True)
class A3ulmlPreset:
    """Serialized Arma 3 Unix Launcher preset and omitted entries in server order."""

    content: str
    omitted: tuple[OmittedEntry, ...]


def _iter_mods(entries: Iterable[ModpackEntry]) -> Generator[A3ulmlMod]:
    for entry in entries:
        if isinstance(entry, CreatorDlc) or not entry.has_workshop_id:
            continue

        yield A3ulmlMod(
            enabled=True,
            name=entry.name,
            path=str(entry.steam_id),
        )


def _iter_omitted_entries(
    entries: Iterable[ModpackEntry],
) -> Generator[OmittedEntry]:
    for entry in entries:
        if isinstance(entry, CreatorDlc):
            yield OmittedCreatorDlc(steam_id=entry.steam_id, name=entry.name)
        elif not entry.has_workshop_id:
            yield OmittedMod(name=entry.name)


def format_a3ulml(modpack: Modpack) -> A3ulmlPreset:
    """Render an Arma 3 Unix Launcher preset for the given Modpack."""
    mods = sorted(_iter_mods(modpack.entries), key=lambda mod: mod.name.casefold())
    content = json.dumps(asdict(A3ulmlPresetModel(mods=mods)), indent=4, ensure_ascii=False)

    return A3ulmlPreset(
        content=content,
        omitted=tuple(_iter_omitted_entries(modpack.entries)),
    )
