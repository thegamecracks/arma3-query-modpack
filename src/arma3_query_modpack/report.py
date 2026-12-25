"""Report omitted entries and Undefined Steam IDs from a Modpack."""

from __future__ import annotations

import logging
from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass
from typing import TYPE_CHECKING, TypeAlias

from .dlc import resolve_dlc_name
from .modpack import CreatorDlc

if TYPE_CHECKING:
    from .modpack import Modpack

__all__ = (
    "OmittedCreatorDlc",
    "OmittedEntry",
    "OmittedMod",
    "log_omitted",
    "log_undefined_steam_ids",
)

log = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True, kw_only=True)
class OmittedCreatorDlc:
    """A Creator DLC omitted from a preset."""

    steam_id: int


@dataclass(frozen=True, slots=True, kw_only=True)
class OmittedMod:
    """A Mod with an Undefined Steam ID omitted from a preset."""

    name: str


OmittedEntry: TypeAlias = OmittedCreatorDlc | OmittedMod


def log_undefined_steam_ids(
    modpack: Modpack,
    omitted: Iterable[OmittedEntry] = (),
) -> None:
    """Log each entry with an Undefined Steam ID in server order."""
    omitted_mods = Counter(entry.name for entry in omitted if isinstance(entry, OmittedMod))

    for entry in modpack.entries:
        if isinstance(entry, CreatorDlc):
            if entry.steam_id == 0:
                log.warning("Creator DLC has an undefined Steam ID (0)")
        elif entry.steam_id == 0:
            if omitted_mods[entry.name]:
                omitted_mods[entry.name] -= 1
                log.warning(
                    "Mod '%s' has an undefined Steam ID (0) and was omitted",
                    entry.name,
                )
            else:
                log.warning("Mod '%s' has an undefined Steam ID (0)", entry.name)


def log_omitted(entries: Iterable[OmittedEntry]) -> None:
    """Log omitted entries in server order after preset output is flushed."""
    for entry in entries:
        if isinstance(entry, OmittedCreatorDlc):
            log.info(
                "Omitted DLC %d (%s)",
                entry.steam_id,
                resolve_dlc_name(entry.steam_id),
            )
