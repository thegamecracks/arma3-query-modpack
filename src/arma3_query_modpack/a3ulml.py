"""Format Arma 3 Unix Launcher .a3ulml presets."""

from __future__ import annotations

from dataclasses import dataclass

from pydantic import BaseModel

from .modpack import CreatorDlc, Modpack
from .report import OmittedCreatorDlc, OmittedEntry, OmittedMod


class A3ulmlMod(BaseModel):
    """A mod entry in an Arma 3 Unix Launcher preset."""

    enabled: bool
    name: str
    path: str


class A3ulmlPresetModel(BaseModel):
    """The top-level schema of an Arma 3 Unix Launcher preset."""

    mods: list[A3ulmlMod]


@dataclass(frozen=True, slots=True, kw_only=True)
class A3ulmlPreset:
    """Serialized Arma 3 Unix Launcher preset and omitted entries in server order."""

    content: str
    omitted: tuple[OmittedEntry, ...]


def format_a3ulml(modpack: Modpack) -> A3ulmlPreset:
    """Render an Arma 3 Unix Launcher preset for the given Modpack."""
    mods: list[A3ulmlMod] = []
    omitted: list[OmittedEntry] = []

    for entry in modpack.entries:
        if isinstance(entry, CreatorDlc):
            omitted.append(OmittedCreatorDlc(steam_id=entry.steam_id))
            continue
        if not entry.has_workshop_id:
            omitted.append(OmittedMod(name=entry.name))
            continue

        mods.append(
            A3ulmlMod(
                enabled=True,
                name=entry.name,
                path=str(entry.steam_id),
            ),
        )

    mods.sort(key=lambda mod: mod.name.casefold())
    content = A3ulmlPresetModel(mods=mods).model_dump_json(indent=4)

    return A3ulmlPreset(content=content, omitted=tuple(omitted))
