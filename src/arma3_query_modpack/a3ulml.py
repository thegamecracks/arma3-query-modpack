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
class A3ulmlOmittedDlc:
    """A Creator DLC omitted from an Arma 3 Unix Launcher preset."""

    steam_id: int


@dataclass(frozen=True, slots=True)
class A3ulmlOmittedMod:
    """A Mod with an undefined Steam ID omitted from a preset."""

    name: str


type A3ulmlOmittedEntry = A3ulmlOmittedDlc | A3ulmlOmittedMod


@dataclass(frozen=True, slots=True)
class A3ulmlPreset:
    """Serialized Arma 3 Unix Launcher preset and omitted entries in server order."""

    content: str
    omitted: tuple[A3ulmlOmittedEntry, ...]


def format_a3ulml(rules: Arma3Rules) -> A3ulmlPreset:
    """Render an Arma 3 Unix Launcher preset for the given server rules."""
    mods: list[A3ulmlMod] = []
    omitted: list[A3ulmlOmittedEntry] = []
    for mod in rules.mods:
        if mod.dlc:
            omitted.append(A3ulmlOmittedDlc(steam_id=mod.steam_id))
            continue
        if mod.steam_id == 0:
            omitted.append(A3ulmlOmittedMod(name=mod.name))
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
    return A3ulmlPreset(content=content, omitted=tuple(omitted))
