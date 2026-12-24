"""Classify Arma 3 server rules into a Modpack."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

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
    """A Creator DLC reported by an Arma 3 server."""

    steam_id: int


type ModpackEntry = Mod | CreatorDlc


@dataclass(frozen=True, slots=True, kw_only=True)
class Modpack:
    """Mods and Creator DLCs required by an Arma 3 server, in server order."""

    entries: tuple[ModpackEntry, ...]

    @classmethod
    def from_rules(cls, rules: Arma3Rules) -> Modpack:
        """Classify server rules into a Modpack."""
        entries: list[ModpackEntry] = []

        for mod in rules.mods:
            if mod.dlc:
                entries.append(CreatorDlc(steam_id=mod.steam_id))
            else:
                entries.append(Mod(steam_id=mod.steam_id, name=mod.name))

        return cls(entries=tuple(entries))
