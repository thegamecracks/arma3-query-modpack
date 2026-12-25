"""Classify Arma 3 server rules into a Modpack."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, TypeAlias

from .dlc import resolve_dlc_name

if TYPE_CHECKING:
    from little_a2s import Arma3Rules


@dataclass(frozen=True, slots=True, kw_only=True)
class Mod:
    """A Mod reported by an Arma 3 server."""

    steam_id: int
    name: str

    @property
    def has_workshop_id(self) -> bool:
        """Whether the Mod reports a defined Workshop ID."""
        return self.steam_id != 0


@dataclass(frozen=True, slots=True, kw_only=True)
class CreatorDlc:
    """A Creator DLC installed locally or required by a server."""

    steam_id: int
    name: str


ModpackEntry: TypeAlias = Mod | CreatorDlc


@dataclass(frozen=True, slots=True, kw_only=True)
class Modpack:
    """Mods and Creator DLCs required by an Arma 3 server, in server order."""

    entries: tuple[ModpackEntry, ...]

    @classmethod
    def from_rules(cls, rules: Arma3Rules) -> Modpack:
        """Classify server rules into a Modpack."""
        entries = tuple(
            CreatorDlc(steam_id=mod.steam_id, name=resolve_dlc_name(mod.steam_id))
            if mod.dlc
            else Mod(steam_id=mod.steam_id, name=mod.name)
            for mod in rules.mods
        )

        return cls(entries=entries)
