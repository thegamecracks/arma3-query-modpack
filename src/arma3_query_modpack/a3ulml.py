"""Format Arma 3 Unix Launcher .a3ulml presets."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from pydantic import BaseModel

if TYPE_CHECKING:
    from little_a2s import Arma3Rules


class A3ulmlMod(BaseModel):
    """A mod entry in an Arma 3 Unix Launcher preset."""

    enabled: bool
    name: str
    path: str


class A3ulmlPresetModel(BaseModel):
    """The top-level schema of an Arma 3 Unix Launcher preset."""

    mods: list[A3ulmlMod]


@dataclass(frozen=True, slots=True)
class A3ulmlPreset:
    """Serialized Arma 3 Unix Launcher preset and omitted Creator DLC IDs."""

    content: str
    omitted_dlcs: tuple[int, ...]


def format_a3ulml(rules: Arma3Rules) -> A3ulmlPreset:
    """Render an Arma 3 Unix Launcher preset for the given server rules."""
    mods: list[A3ulmlMod] = []
    omitted_dlcs: list[int] = []
    for mod in rules.mods:
        if mod.dlc:
            omitted_dlcs.append(mod.steam_id)
            continue
        mods.append(
            A3ulmlMod(
                enabled=True,
                name=mod.name,
                path=str(mod.steam_id),
            ),
        )
    mods.sort(key=lambda mod: mod.name.casefold())
    content = A3ulmlPresetModel(mods=mods).model_dump_json(indent=4)
    return A3ulmlPreset(content=content, omitted_dlcs=tuple(omitted_dlcs))
