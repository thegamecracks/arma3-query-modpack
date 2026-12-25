"""Report omitted entries and Undefined Steam IDs from a Modpack."""

from __future__ import annotations

import logging
from collections import Counter
from collections.abc import Iterable
from typing import TYPE_CHECKING

from .modpack import CreatorDlc, ModpackEntry

if TYPE_CHECKING:
    from .modpack import Modpack

__all__ = (
    "log_omitted",
    "log_undefined_steam_ids",
)

log = logging.getLogger(__name__)


def log_undefined_steam_ids(
    modpack: Modpack,
    omitted: Iterable[ModpackEntry] = (),
) -> None:
    """Log each entry with an Undefined Steam ID in server order."""
    omitted_entries = Counter(omitted)

    for entry in modpack.entries:
        if isinstance(entry, CreatorDlc):
            if entry.steam_id == 0:
                log.warning("Creator DLC has an undefined Steam ID (0)")
        elif entry.steam_id == 0:
            if omitted_entries[entry]:
                omitted_entries[entry] -= 1
                log.warning(
                    "Mod '%s' has an undefined Steam ID (0) and was omitted",
                    entry.name,
                )
            else:
                log.warning("Mod '%s' has an undefined Steam ID (0)", entry.name)


def log_omitted(entries: Iterable[ModpackEntry]) -> None:
    """Log omitted entries in server order after preset output is flushed."""
    for entry in entries:
        if isinstance(entry, CreatorDlc):
            log.info(
                "Omitted DLC %d (%s)",
                entry.steam_id,
                entry.name,
            )
